package mcp

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"strings"

	"formstarter-engine/internal/config"
	"formstarter-engine/internal/consent"
	"formstarter-engine/internal/doc"
	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/reach"
)

type Stdio struct {
	Folder   string
	Connect  string
	Headless bool
	inside   *Server
	version  string
	agent    string
}

func (b *Stdio) here(line []byte) string {
	if b.inside == nil {
		b.inside = &Server{Who: Headless}
	}
	b.inside.App = App{Doc: doc.Open(b.Folder, nil), Consent: consent.New(b.Folder, func(any) {}), Folder: b.Folder}
	return b.inside.Handle(line, "")
}

func (b *Stdio) running() (address string, open bool) {
	if b.Headless {
		return "", false
	}
	address, err := reach.Address(b.Connect, b.Folder)
	if err != nil {
		return "", false
	}
	health, ok := reach.Ask(address)
	return address, ok && (b.Connect != "" || health.Data == "" || health.Data == config.DataMark(b.Folder))
}

func (b *Stdio) reply(line []byte) string {
	var msg struct {
		ID     json.RawMessage `json:"id"`
		Method string          `json:"method"`
		Params struct {
			ClientInfo struct {
				Name string `json:"name"`
			} `json:"clientInfo"`
		} `json:"params"`
	}
	_ = json.Unmarshal(line, &msg)
	first := msg.Method == "initialize"
	if first {
		b.version, b.agent = "", Name(msg.Params.ClientInfo.Name)
	}
	refuse := func(said string) string {
		if len(msg.ID) == 0 || string(msg.ID) == "null" {
			return ""
		}
		return jsonx.Text(Refuse(msg.ID, Internal, said, nil))
	}
	address, open := b.running()
	if !open {
		if b.Connect != "" {
			return refuse("FormStarter is not accepting connections at " + address + ". Start the app, then retry; this call did not run.")
		}
		return b.here(line)
	}
	key, err := reach.Key(b.Folder)
	if err != nil {
		return refuse(err.Error() + " Start FormStarter, then retry.")
	}
	body, err := reach.Send(address, key, line, b.version, b.agent)
	var refused *reach.Refused
	switch {
	case errors.Is(err, reach.ErrClosed) && b.Connect == "":
		return b.here(line)
	case errors.Is(err, reach.ErrLost):
		if msg.Method == "tools/call" {
			return refuse("The reply was lost, so this call may have run. Read the notes before sending it again. (" + err.Error() + ")")
		}
		return refuse("The reply was lost. (" + err.Error() + ")")
	case errors.As(err, &refused):
		return refuse(refused.Said)
	case err != nil:
		return refuse("FormStarter is not accepting connections at " + address + ". Start the app, then retry; this call did not run.")
	}
	if first {
		_ = b.here(line)
		var hello struct {
			Result struct {
				Version string `json:"protocolVersion"`
			} `json:"result"`
		}
		if json.Unmarshal(body, &hello) == nil {
			b.version = hello.Result.Version
		}
	}
	return string(body)
}

func (b *Stdio) Serve(in io.Reader, out io.Writer) error {
	lines := bufio.NewReader(in)
	for {
		line, err := lines.ReadBytes('\n')
		if line = bytes.TrimSpace(line); len(line) > 0 {
			if answer := strings.TrimSpace(b.reply(line)); answer != "" {
				if _, err := io.WriteString(out, answer+"\n"); err != nil {
					return err
				}
			}
		}
		if errors.Is(err, io.EOF) {
			return nil
		}
		if err != nil {
			return err
		}
	}
}

func Check(folder string) (string, error) {
	asked := []any{
		map[string]any{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": map[string]any{"protocolVersion": Newest, "capabilities": map[string]any{}, "clientInfo": map[string]string{"name": "check", "version": "1"}}},
		map[string]any{"jsonrpc": "2.0", "method": "notifications/initialized"},
		map[string]any{"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": map[string]any{}},
	}
	var in, out bytes.Buffer
	for _, message := range asked {
		in.WriteString(jsonx.Text(message) + "\n")
	}
	if err := (&Stdio{Folder: folder}).Serve(&in, &out); err != nil {
		return "", err
	}
	var app, version string
	tools := 0
	for line := range strings.Lines(out.String()) {
		var got struct {
			ID     int      `json:"id"`
			Error  *Failure `json:"error"`
			Result struct {
				Info  map[string]string `json:"serverInfo"`
				Tools []json.RawMessage `json:"tools"`
			} `json:"result"`
		}
		if err := json.Unmarshal([]byte(line), &got); err != nil {
			return "", err
		}
		if got.Error != nil {
			return "", got.Error
		}
		if got.ID == 1 {
			app, version = got.Result.Info["name"], got.Result.Info["version"]
		} else {
			tools = len(got.Result.Tools)
		}
	}
	if app == "" || tools == 0 {
		return "", fmt.Errorf("the MCP server answered with no name or no tools")
	}
	return jsonx.Text(struct {
		App        string   `json:"app"`
		Version    string   `json:"version"`
		Tools      int      `json:"tools"`
		Transports []string `json:"transports"`
	}{app, version, tools, []string{"stdio"}}), nil
}
