package main

import (
	"sort"
	"sync"
)

// Order is one of the three demo orders; approvals are kept in memory (restarting resets them).
type Order struct {
	ID         string `json:"id"`
	Customer   string `json:"customer"`
	Department string `json:"department"`
	Amount     int    `json:"amount"`
	Status     string `json:"status"`
}

type orderStore struct {
	mu     sync.Mutex
	orders map[string]Order
}

var store = &orderStore{orders: map[string]Order{
	"o-1001": {ID: "o-1001", Customer: "Contoso", Department: "finance", Amount: 2500, Status: "open"},
	"o-1002": {ID: "o-1002", Customer: "Fabrikam", Department: "finance", Amount: 25000, Status: "open"},
	"o-1003": {ID: "o-1003", Customer: "Northwind", Department: "sales", Amount: 800, Status: "open"},
}}

func (s *orderStore) all() []Order {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := make([]Order, 0, len(s.orders))
	for _, o := range s.orders {
		out = append(out, o)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out
}

func (s *orderStore) find(id string) (Order, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	o, ok := s.orders[id]
	return o, ok
}

func (s *orderStore) approve(id string) Order {
	s.mu.Lock()
	defer s.mu.Unlock()
	o := s.orders[id]
	o.Status = "approved"
	s.orders[id] = o
	return o
}
