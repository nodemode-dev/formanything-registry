package main

import (
	"embed"
	"io/fs"
)

//go:embed all:bundle
var packed embed.FS

func bundled() fs.FS {
	inside, err := fs.Sub(packed, "bundle")
	if err != nil {
		panic(err)
	}
	return inside
}

//go:embed NOTICES.txt
var notices string
