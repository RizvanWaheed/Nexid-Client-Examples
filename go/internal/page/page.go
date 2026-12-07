// Package page renders the small HTML pages of the Go web examples. Standard library only.
package page

import (
	"fmt"
	"html/template"
	"net/http"
	"sort"
)

var layout = template.Must(template.New("page").Parse(`<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{{.Title}}</title>
<style>
body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#1f2933}
button{font:inherit;padding:.35rem .8rem;margin:.15rem;border:1px solid #9aa5b1;border-radius:.3rem;background:#f5f7fa;cursor:pointer}
pre{background:#f5f7fa;padding:.8rem;overflow:auto;border-radius:.3rem}
table{border-collapse:collapse}td,th{border:1px solid #d9e2ec;padding:.25rem .5rem;text-align:left;vertical-align:top}
.note{background:#fff8e1;border:1px solid #f0c36d;padding:.6rem;border-radius:.3rem}
</style></head><body>{{.Body}}</body></html>`))

// Write renders a page; body is trusted HTML built with E and Claims.
func Write(w http.ResponseWriter, status int, title string, body template.HTML) {
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	w.Header().Set("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'")
	w.WriteHeader(status)
	_ = layout.Execute(w, struct {
		Title string
		Body  template.HTML
	}{title, body})
}

// E escapes text for HTML.
func E(v any) string { return template.HTMLEscapeString(fmt.Sprint(v)) }

// Claims is a two-column table of claims, sorted by name.
func Claims(claims map[string]any) string {
	names := make([]string, 0, len(claims))
	for name := range claims {
		names = append(names, name)
	}
	sort.Strings(names)
	out := "<table>"
	for _, name := range names {
		out += "<tr><th>" + E(name) + "</th><td>" + E(claims[name]) + "</td></tr>"
	}
	return out + "</table>"
}
