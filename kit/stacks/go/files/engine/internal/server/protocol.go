package server

import (
	"encoding/json"
	"io"
	"net/http"
	"slices"

	"formstarter-engine/internal/guard"
	"formstarter-engine/internal/mcp"
)

const messageMax = 8 << 20

func (e *Engine) protocol(mux *http.ServeMux) {
	mux.HandleFunc("POST /mcp", e.post)
	mux.HandleFunc("/mcp", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Allow", http.MethodPost)
		w.WriteHeader(http.StatusMethodNotAllowed)
	})
}

func headersFit(r *http.Request, raw []byte) string {
	var msg struct {
		Method string `json:"method"`
		Params struct {
			Name string `json:"name"`
		} `json:"params"`
	}
	if json.Unmarshal(raw, &msg) != nil {
		return ""
	}
	if r.Header.Get("Mcp-Method") != msg.Method {
		return "The Mcp-Method header must match the request method."
	}
	if msg.Method == "tools/call" && r.Header.Get("Mcp-Name") != msg.Params.Name {
		return "The Mcp-Name header must match the request name."
	}
	return ""
}

func (e *Engine) post(w http.ResponseWriter, r *http.Request) {
	raw, err := io.ReadAll(http.MaxBytesReader(w, r.Body, messageMax))
	if err != nil {
		reply(w, http.StatusRequestEntityTooLarge, mcp.Refuse(nil, -32600, "The message is too large.", nil))
		return
	}
	version := r.Header.Get("MCP-Protocol-Version")
	if version == mcp.Modern {
		if bad := headersFit(r, raw); bad != "" {
			reply(w, http.StatusBadRequest, mcp.Refuse(nil, mcp.HeaderMismatch, bad, nil))
			return
		}
	} else if version != "" && !slices.Contains(mcp.Supported, version) {
		reply(w, http.StatusBadRequest, mcp.Refuse(nil, mcp.UnsupportedVersion, "Unsupported protocol version.", mcp.Versions(version)))
		return
	}
	server := &mcp.Server{App: mcp.App{Doc: e.doc, Consent: e.consent, Folder: e.folder}, Who: mcp.Outside}
	var answer string
	if label, tab := guard.Tab(guard.Caller(r)); tab {
		server.Who, server.Client = guard.Caller(r), label
		answer = server.Handle(raw, version)
	} else {
		server.Client = mcp.Name(r.Header.Get("X-FormStarter-Agent"))
		calls := e.outside.Asked(server.Client, raw)
		answer = server.Handle(raw, version)
		e.outside.Answered(calls, []byte(answer))
	}
	if answer == "" {
		w.WriteHeader(http.StatusAccepted)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	_, _ = io.WriteString(w, answer)
}
