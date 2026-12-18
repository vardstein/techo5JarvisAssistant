package sendspin

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/Sendspin/sendspin-go/pkg/protocol"
	"github.com/gorilla/websocket"
	esphome "github.com/ygelfand/go-esphome-device"
)

// The daemon stopping is a restart, which Music Assistant dials back. Only leaving the server for
// good is the user asking to go, which it does not dial back (GENBU-274).
func TestGoodbyeFor(t *testing.T) {
	daemon, stopDaemon := context.WithCancel(context.Background())
	running, stopRunning := context.WithCancelCause(daemon)
	session, stopSession := context.WithCancel(running)
	defer stopSession()
	stopDaemon()
	if got := goodbyeFor(session); got != "restart" {
		t.Errorf("the daemon stopping: %q, want restart", got)
	}
	stopRunning(nil)

	running, stopRunning = context.WithCancelCause(context.Background())
	session, stopSession = context.WithCancel(running)
	defer stopSession()
	stopRunning(errLeft)
	if got := goodbyeFor(session); got != "user_request" {
		t.Errorf("leaving for good: %q, want user_request", got)
	}
}

// The switch turned off ends the sessions for good. The daemon stopping does not.
func TestTheSwitchOffIsForGood(t *testing.T) {
	for name, c := range map[string]struct {
		stop func(*Player)
		want string
	}{
		"the switch turned off": {(*Player).switchOff, "user_request"},
		"the daemon stopping":   {func(p *Player) { p.stop(nil) }, "restart"},
	} {
		ctx, cancel := context.WithCancelCause(context.Background())
		done := make(chan struct{})
		close(done)
		p := &Player{state: &esphome.TextSensor{}, running: cancel, done: done}
		c.stop(p)
		if got := goodbyeFor(ctx); got != c.want {
			t.Errorf("%s: %q, want %q", name, got, c.want)
		}
	}
}

// Pairing the server it already has again is a restart. Unpairing or moving to another server is
// leaving the old one.
func TestRepairing(t *testing.T) {
	for _, c := range []struct {
		was, ip string
		want    string
	}{
		{"192.0.2.10", "192.0.2.10", "restart"},
		{"192.0.2.10", "", "user_request"},
		{"192.0.2.10", "192.0.2.20", "user_request"},
		{"", "192.0.2.10", "user_request"},
		{"", "", "user_request"},
	} {
		ctx, cancel := context.WithCancelCause(context.Background())
		cancel(repairing(c.was, c.ip))
		if got := goodbyeFor(ctx); got != c.want {
			t.Errorf("from %q to %q: %q, want %q", c.was, c.ip, got, c.want)
		}
	}
}

// Leaving, a session says goodbye for its reason, read off a real socket as the server reads it.
func TestLeavingSaysGoodbye(t *testing.T) {
	for name, c := range map[string]struct {
		cause error
		want  string
	}{
		"the daemon stopping": {nil, "restart"},
		"leaving for good":    {errLeft, "user_request"},
	} {
		got := make(chan string, 1)
		up := websocket.Upgrader{}
		srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			c, err := up.Upgrade(w, r, nil)
			if err != nil {
				return
			}
			defer c.Close()
			var msg struct {
				Type    string `json:"type"`
				Payload struct {
					Reason string `json:"reason"`
				} `json:"payload"`
			}
			_, b, err := c.ReadMessage()
			if err == nil && json.Unmarshal(b, &msg) == nil && msg.Type == "client/goodbye" {
				got <- msg.Payload.Reason
			}
		}))

		conn, _, err := websocket.DefaultDialer.Dial("ws"+strings.TrimPrefix(srv.URL, "http"), nil)
		if err != nil {
			srv.Close()
			t.Fatal(err)
		}
		s := &session{client: protocol.NewClientFromConn(protocol.Config{}, conn)}
		ctx, cancel := context.WithCancelCause(context.Background())
		cancel(c.cause)
		s.leave(ctx)

		select {
		case reason := <-got:
			if reason != c.want {
				t.Errorf("%s: the server heard goodbye %q, want %q", name, reason, c.want)
			}
		case <-time.After(5 * time.Second):
			t.Errorf("%s: the server heard no goodbye", name)
		}
		conn.Close()
		srv.Close()
	}
}
