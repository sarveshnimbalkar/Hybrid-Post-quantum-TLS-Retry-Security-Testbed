package main

import "testing"

func TestFramesRetainOnlyLocations(t *testing.T) {
	out := frames([]frame{{PC: 0x123, File: "client.go", Line: 7}})
	if len(out) != 1 || len(out[0]) != 4 || out[0]["pc"] != "0x123" || out[0]["function"] != "" {
		t.Fatal(out)
	}
}

func TestEmptyFramesRemainEmpty(t *testing.T) {
	if len(frames(nil)) != 0 {
		t.Fatal("unexpected frames")
	}
}
