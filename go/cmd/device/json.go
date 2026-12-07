package main

import (
	"encoding/json"
	"io"
	"net/http"
)

func jsonDecode(resp *http.Response, out any) error {
	return json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(out)
}
