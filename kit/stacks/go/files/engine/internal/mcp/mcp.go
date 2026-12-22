package mcp

import (
	"encoding/json"
	"errors"
	"slices"
	"strings"

	"formstarter-engine/internal/command"
	"formstarter-engine/internal/config"
	"formstarter-engine/internal/consent"
	"formstarter-engine/internal/doc"
	"formstarter-engine/internal/guard"
	"formstarter-engine/internal/jsonx"
)

const (
	Modern      = "2026-07-28"
	Newest      = "2025-11-25"
	metaVersion = "io.modelcontextprotocol/protocolVersion"
	metaCaps    = "io.modelcontextprotocol/clientCapabilities"
	metaInfo    = "io.modelcontextprotocol/serverInfo"
)

const (
	Outside  = "outside"
	Headless = "headless"
)

const (
	parseError         = -32700
	invalidRequest     = -32600
	methodNotFound     = -32601
	invalidParams      = -32602
	Internal           = -32603
	UnsupportedVersion = -32022
	HeaderMismatch     = -32020
)

var Supported = []string{Modern, Newest, "2025-06-18", "2025-03-26", "2024-11-05"}

type App struct {
	Doc     *doc.Document
	Consent *consent.Desk
	Folder  string
}

type Server struct {
	App    App
	Who    string
	Client string
	legacy bool
}

type Failure struct {
	Code    int    `json:"code"`
	Message string `json:"message"`
	Data    any    `json:"data,omitempty"`
}

func (f *Failure) Error() string { return f.Message }

type Reply struct {
	Version string          `json:"jsonrpc"`
	ID      json.RawMessage `json:"id"`
	Result  any             `json:"result,omitempty"`
	Error   *Failure        `json:"error,omitempty"`
}

var none = json.RawMessage("null")

func Refuse(id json.RawMessage, code int, message string, data any) Reply {
	if len(id) == 0 {
		id = none
	}
	return Reply{Version: "2.0", ID: id, Error: &Failure{code, message, data}}
}

func Versions(asked any) map[string]any {
	return map[string]any{"supported": Supported, "requested": asked}
}

func tabOf(who string) (string, bool) { return guard.Tab(who) }

func isLegacy(version string) bool {
	return version != Modern && slices.Contains(Supported, version)
}

func info() map[string]string {
	return map[string]string{"name": config.AppID, "title": config.AppName, "version": config.Version}
}

func capabilities() map[string]any {
	return map[string]any{"tools": map[string]bool{"listChanged": false}}
}

func (s *Server) initialize(params map[string]any) any {
	s.legacy = true
	version, _ := params["protocolVersion"].(string)
	if !isLegacy(version) {
		version = Newest
	}
	client, _ := params["clientInfo"].(map[string]any)
	if name, ok := client["name"].(string); ok && s.Client == "" {
		s.Client = Name(name)
	}
	return map[string]any{"protocolVersion": version, "capabilities": capabilities(), "serverInfo": info(), "instructions": instructions}
}

func (s *Server) discover() any {
	return map[string]any{"resultType": "complete", "supportedVersions": Supported, "capabilities": capabilities(), "_meta": map[string]any{metaInfo: info()},
		"instructions": instructions, "ttlMs": 60000, "cacheScope": "public"}
}

func (s *Server) era(params map[string]any, hint string) (modern bool, err error) {
	meta, _ := params["_meta"].(map[string]any)
	asked, there := meta[metaVersion]
	if !there {
		if s.legacy || isLegacy(hint) {
			return false, nil
		}
		return false, &Failure{Code: invalidParams, Message: "Missing _meta " + metaVersion + ". Send server/discover first, or initialize for the earlier lifecycle."}
	}
	version, _ := asked.(string)
	if !slices.Contains(Supported, version) {
		return false, &Failure{Code: UnsupportedVersion, Message: "Unsupported protocol version.", Data: Versions(asked)}
	}
	if _, ok := meta[metaCaps]; !ok && version == Modern {
		return false, &Failure{Code: invalidParams, Message: "Missing _meta " + metaCaps + "."}
	}
	return version == Modern, nil
}

func answer(data any) Result {
	text := jsonx.Text(data)
	if r := []rune(text); len(r) > maxText {
		text = string(r[:maxText]) + `..."truncated"`
	}
	return Result{Content: []Part{{"text", text}}, Structured: data}
}

func failed(said string, more ...string) Result {
	data := map[string]any{"ok": false, "error": said}
	for _, name := range more {
		data[name] = true
	}
	out := answer(data)
	out.IsError = true
	return out
}

func (s *Server) call(params map[string]any) (Result, error) {
	name, ok := params["name"].(string)
	if !ok {
		return Result{}, &Failure{Code: invalidParams, Message: "tools/call needs a tool name."}
	}
	args, ok := params["arguments"].(map[string]any)
	if !ok {
		if params["arguments"] != nil {
			return Result{}, &Failure{Code: invalidParams, Message: "Tool arguments must be an object."}
		}
		args = map[string]any{}
	}
	tools := Tools()
	at := slices.IndexFunc(tools, func(t Tool) bool { return t.Name == name })
	if at < 0 {
		return Result{}, &Failure{Code: invalidParams, Message: "Unknown tool: " + name + ". formstarter_list_commands lists the commands; formstarter_execute runs any of them by name."}
	}
	if bad := misfit(args, tools[at].Input); bad != "" {
		return failed(bad + " " + takes(tools[at].Input)), nil
	}
	data, err := tools[at].run(s, args)
	var refused *consent.Refused
	var window *windowOnly
	switch {
	case errors.As(err, &refused):
		return failed(refused.Said, "refused"), nil
	case errors.As(err, &window):
		return failed(window.said, "refused", "window_only"), nil
	case err != nil:
		return failed(command.Said(err)), nil
	}
	return answer(data), nil
}

func (s *Server) dispatch(method string, params map[string]any, hint string) (any, error) {
	switch method {
	case "initialize":
		return s.initialize(params), nil
	case "server/discover":
		meta, _ := params["_meta"].(map[string]any)
		if asked, there := meta[metaVersion]; there {
			if version, _ := asked.(string); !slices.Contains(Supported, version) {
				return nil, &Failure{Code: UnsupportedVersion, Message: "Unsupported protocol version.", Data: Versions(asked)}
			}
		}
		return s.discover(), nil
	case "ping":
		return map[string]any{}, nil
	}
	modern, err := s.era(params, hint)
	if err != nil {
		return nil, err
	}
	if method == "tools/call" {
		result, err := s.call(params)
		if err == nil && modern {
			result.Kind, result.Meta = "complete", map[string]any{metaInfo: info()}
		}
		return result, err
	}
	lists := map[string]string{"tools/list": "tools", "resources/list": "resources", "resources/templates/list": "resourceTemplates", "prompts/list": "prompts"}
	name, ok := lists[method]
	if !ok {
		return nil, &Failure{Code: methodNotFound, Message: "Method not found: " + method + "."}
	}
	out := map[string]any{name: []any{}}
	if name == "tools" {
		out[name] = Tools()
	}
	if modern {
		out["ttlMs"], out["cacheScope"], out["resultType"], out["_meta"] = 60000, "public", "complete", map[string]any{metaInfo: info()}
	}
	return out, nil
}

func (s *Server) one(raw json.RawMessage, hint string) *Reply {
	var msg struct {
		Version string          `json:"jsonrpc"`
		ID      json.RawMessage `json:"id"`
		Method  *string         `json:"method"`
		Params  map[string]any  `json:"params"`
		Result  json.RawMessage `json:"result"`
		Error   json.RawMessage `json:"error"`
	}
	if json.Unmarshal(raw, &msg) != nil || msg.Version != "2.0" {
		reply := Refuse(nil, invalidRequest, "Not a JSON-RPC 2.0 message.", nil)
		return &reply
	}
	if msg.Method == nil {
		if msg.Result != nil || msg.Error != nil {
			return nil
		}
		reply := Refuse(msg.ID, invalidRequest, "A request needs a method.", nil)
		return &reply
	}
	if len(msg.ID) == 0 || string(msg.ID) == "null" {
		return nil
	}
	result, err := s.dispatch(*msg.Method, msg.Params, hint)
	if err != nil {
		var known *Failure
		if !errors.As(err, &known) {
			known = &Failure{Code: Internal, Message: err.Error()}
		}
		return &Reply{Version: "2.0", ID: msg.ID, Error: known}
	}
	return &Reply{Version: "2.0", ID: msg.ID, Result: result}
}

func (s *Server) Handle(text []byte, hint string) string {
	if !json.Valid(text) {
		return jsonx.Text(Refuse(nil, parseError, "Parse error.", nil))
	}
	var many []json.RawMessage
	if json.Unmarshal(text, &many) != nil {
		if reply := s.one(text, hint); reply != nil {
			return jsonx.Text(reply)
		}
		return ""
	}
	out := []*Reply{}
	for _, raw := range many {
		if reply := s.one(raw, hint); reply != nil {
			out = append(out, reply)
		}
	}
	if len(out) == 0 {
		return ""
	}
	return jsonx.Text(out)
}

func Name(given string) string {
	out := []rune(strings.Map(func(r rune) rune {
		if r < 32 || r == 127 {
			return -1
		}
		return r
	}, given))
	return string(out[:min(len(out), consent.NameMax)])
}
