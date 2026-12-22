package live

import (
	"sync"

	"formstarter-engine/internal/jsonx"
)

type Hub struct {
	mu    sync.Mutex
	limit int
	rooms map[chan string]bool
}

func New(limit int) *Hub { return &Hub{limit: limit, rooms: map[chan string]bool{}} }

func (h *Hub) Join() (chan string, bool) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if len(h.rooms) >= h.limit {
		return nil, false
	}
	room := make(chan string, 4096)
	h.rooms[room] = true
	return room, true
}

func (h *Hub) Leave(room chan string) {
	h.mu.Lock()
	defer h.mu.Unlock()
	delete(h.rooms, room)
}

func (h *Hub) Publish(message any) {
	text := jsonx.Text(message)
	h.mu.Lock()
	defer h.mu.Unlock()
	for room := range h.rooms {
		select {
		case room <- text:
		default:
		}
	}
}
