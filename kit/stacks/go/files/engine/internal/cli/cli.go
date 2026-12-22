package cli

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"slices"
	"strconv"
	"strings"

	"formstarter-engine/internal/command"
	"formstarter-engine/internal/config"
	"formstarter-engine/internal/doc"
	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/mcp"
	"formstarter-engine/internal/reach"
)

const (
	good   = 0
	failed = 1
	usage  = 2
)

const help = `usage: formstarter-engine <command> [options]

  run mcp [--check]                  MCP server on standard input and output (mcp and --mcp do the
                                     same); --check prints its name, version and tool count
      [--connect HOST:PORT|auto]     only through that running engine, never on its own
      [--headless]                   never through a running engine
  commands [FILTER]                  print the command catalogue as JSON
  run NAME [PARAMS]                  run a command; PARAMS is a JSON object, or key=value words
  doc                                print the notes and the revision
  undo [N]                           undo the last N changes (1 when omitted)
  redo [N]                           redo N changes undo took back

shared: --settings-dir DIR (empty means a throwaway folder), --compact, --version, --help
--notices prints the licences of the software inside the engine
Each command prints one JSON object. When the engine is running the command goes through it,
so the window shows the change; otherwise it runs here on the same data folder.
exit codes: 0 success, 1 a command failed, 2 usage error
With no command the engine starts: --port N, --user-data-dir DIR, --portable, --log-level LEVEL
`

type misuse struct{ said string }

func (m *misuse) Error() string { return m.said }

func wrong(format string, a ...any) error { return &misuse{fmt.Sprintf(format, a...)} }

type words struct {
	plain    []string
	settings *string
	connect  *string
	compact  bool
	headless bool
	check    bool
}

func Served(args []string) bool {
	return len(args) > 0 && (!strings.HasPrefix(args[0], "-") || slices.Contains([]string{"--help", "-h", "--version", "--mcp"}, args[0]))
}

func split(args []string) (words, error) {
	var w words
	for i := 0; i < len(args); i++ {
		name, value, inline := strings.Cut(args[i], "=")
		switch {
		case args[i] == "--":
			w.plain = append(w.plain, args[i+1:]...)
			return w, nil
		case name == "--settings-dir" || name == "--connect":
			if !inline {
				if i++; i >= len(args) {
					return w, wrong("The option %s needs a value.", name)
				}
				value = args[i]
			}
			if name == "--connect" {
				w.connect = &value
			} else {
				w.settings = &value
			}
		case args[i] == "--compact":
			w.compact = true
		case args[i] == "--headless":
			w.headless = true
		case args[i] == "--check":
			w.check = true
		case strings.HasPrefix(args[i], "--"):
			return w, wrong("Unknown option %s.", name)
		default:
			w.plain = append(w.plain, args[i])
		}
	}
	return w, nil
}

func paramsOf(given []string) (map[string]any, error) {
	out := map[string]any{}
	if len(given) == 1 && strings.HasPrefix(strings.TrimSpace(given[0]), "{") {
		if err := json.Unmarshal([]byte(given[0]), &out); err != nil {
			return nil, wrong("PARAMS is not JSON: %v.", err)
		}
		return out, nil
	}
	for _, word := range given {
		key, raw, ok := strings.Cut(word, "=")
		if !ok || key == "" {
			return nil, wrong("Write each parameter as key=value, or give one JSON object.")
		}
		var value any
		if json.Unmarshal([]byte(raw), &value) != nil {
			value = raw
		}
		out[key] = value
	}
	return out, nil
}

func stepsOf(given []string) (int, error) {
	if len(given) > 1 {
		return 0, wrong("Give at most one step count.")
	}
	if len(given) == 0 {
		return 1, nil
	}
	steps, err := strconv.Atoi(given[0])
	if err != nil {
		return 0, wrong("The step count is a whole number.")
	}
	if steps < 1 || steps > 200 {
		return 0, wrong("The step count is between 1 and 200.")
	}
	return steps, nil
}

type desk struct {
	folder string
	errs   io.Writer
}

func (d desk) through(tool string, args map[string]any, alone func(*doc.Document) (any, error)) (any, error) {
	address, err := reach.Address("", d.folder)
	if err != nil {
		return nil, err
	}
	health, open := reach.Ask(address)
	if !open {
		return alone(doc.Open(d.folder, nil))
	}
	if health.Data != "" && health.Data != config.DataMark(d.folder) {
		return nil, errors.New(reach.OtherFolder(address, d.folder))
	}
	if health.Restart {
		_, _ = fmt.Fprintln(d.errs, reach.Restart)
	}
	key, err := reach.Key(d.folder)
	if err != nil {
		return nil, err
	}
	line := jsonx.Text(map[string]any{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": map[string]any{"name": tool, "arguments": args}})
	body, err := reach.Send(address, key, []byte(line), mcp.Newest, "the formstarter command line")
	if err != nil {
		return nil, fmt.Errorf("The engine stopped answering or refused the call: %w.", err)
	}
	var got struct {
		Error  *mcp.Failure `json:"error"`
		Result struct {
			Data    map[string]any `json:"structuredContent"`
			IsError bool           `json:"isError"`
		} `json:"result"`
	}
	if json.Unmarshal(body, &got) != nil {
		return nil, errors.New("The engine's /mcp answered something that is not JSON.")
	}
	if got.Error != nil {
		return nil, got.Error
	}
	if said, _ := got.Result.Data["error"].(string); got.Result.IsError {
		return nil, errors.New(said)
	}
	return got.Result.Data, nil
}

func (d desk) do(name string, w words) (any, error) {
	switch name {
	case "commands":
		if len(w.plain) > 1 {
			return nil, wrong("commands takes at most one filter.")
		}
		return map[string]any{"commands": command.Catalogue(strings.Join(w.plain, ""))}, nil
	case "doc":
		if len(w.plain) > 0 {
			return nil, wrong("doc takes no arguments.")
		}
		return d.through("formstarter_get_doc", map[string]any{}, func(held *doc.Document) (any, error) { return held.Snapshot(), nil })
	case "undo", "redo":
		steps, err := stepsOf(w.plain)
		if err != nil {
			return nil, err
		}
		return d.through("formstarter_"+name, map[string]any{"steps": steps}, func(held *doc.Document) (any, error) {
			if name == "undo" {
				return held.Undo(steps)
			}
			return held.Redo(steps)
		})
	}
	if len(w.plain) == 0 {
		return nil, wrong("run needs a command name.")
	}
	params, err := paramsOf(w.plain[1:])
	if err != nil {
		return nil, err
	}
	if c := command.Find(w.plain[0]); c != nil && c.WindowOnly {
		return nil, errors.New(c.WindowRefusal())
	}
	return d.through("formstarter_execute", map[string]any{"command": w.plain[0], "params": params}, func(held *doc.Document) (any, error) {
		return command.Run(held, w.plain[0], params)
	})
}

func serveMCP(w words, folder string, in io.Reader, out io.Writer) error {
	if len(w.plain) > 0 {
		return wrong("mcp takes no positional arguments.")
	}
	bridge := mcp.Stdio{Folder: folder, Headless: w.headless}
	if w.connect != nil {
		if w.headless {
			return wrong("--connect and --headless cannot be used together.")
		}
		if *w.connect == "" {
			return wrong("--connect needs HOST:PORT or auto; it never falls back to headless.")
		}
		if _, err := reach.Address(*w.connect, folder); err != nil {
			return wrong("%v", err)
		}
		bridge.Connect = *w.connect
	}
	return bridge.Serve(in, out)
}

func Run(args []string, in io.Reader, out, errs io.Writer) int {
	if len(args) > 1 && args[0] == "run" && slices.Contains([]string{"run", "cli", "--mcp"}, args[1]) {
		args = args[1:]
	}
	if args[0] == "cli" {
		if args = args[1:]; len(args) == 0 {
			args = []string{"help"}
		}
	}
	name, rest := args[0], args[1:]
	switch {
	case name == "help" || name == "--help" || name == "-h":
		_, _ = io.WriteString(out, help)
		return good
	case name == "--version" || name == "version":
		_, _ = fmt.Fprintln(out, jsonx.Text(map[string]string{"app": config.AppID, "version": config.Version}))
		return good
	case name == "run" && len(rest) > 0 && rest[0] == "mcp":
		name, rest = "mcp", rest[1:]
	case name == "--mcp":
		name = "mcp"
	}
	if !slices.Contains([]string{"mcp", "commands", "run", "doc", "undo", "redo"}, name) {
		_, _ = fmt.Fprintf(errs, "Unknown command %s. Run formstarter-engine --help.\n", name)
		return usage
	}
	w, err := split(rest)
	if err == nil && name != "mcp" && (w.check || w.headless || w.connect != nil) {
		err = wrong("--check, --headless and --connect belong to run mcp.")
	}
	if err == nil {
		err = settings(w)
	}
	folder, _ := config.DataFolder()
	var result any
	if err == nil {
		switch {
		case name == "mcp" && w.check:
			var said string
			if said, err = mcp.Check(folder); err == nil {
				_, _ = fmt.Fprintln(out, said)
			}
		case name == "mcp":
			err = serveMCP(w, folder, in, out)
		default:
			result, err = desk{folder, errs}.do(name, w)
		}
	}
	var bad *misuse
	switch {
	case errors.As(err, &bad):
		_, _ = fmt.Fprintf(errs, "formstarter-engine %s: %v\n", name, err)
		return usage
	case err != nil && name == "mcp":
		_, _ = fmt.Fprintln(errs, err)
		return failed
	case err != nil:
		_, _ = fmt.Fprintln(out, jsonx.Text(map[string]any{"ok": false, "error": command.Said(err)}))
		return failed
	case name == "mcp":
		return good
	case w.compact:
		_, _ = fmt.Fprintln(out, jsonx.Text(result))
	default:
		_, _ = fmt.Fprintln(out, jsonx.Pretty(result))
	}
	return good
}

func settings(w words) error {
	if w.settings == nil {
		return nil
	}
	folder := *w.settings
	if folder == "" {
		made, err := os.MkdirTemp("", "formstarter-cli-")
		if err != nil {
			return err
		}
		folder = made
	}
	return os.Setenv("FORMSTARTER_DATA_DIR", folder)
}
