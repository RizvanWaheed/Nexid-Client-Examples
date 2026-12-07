// A NAS authenticating users against Nexid RADIUS (UDP 1812, PAP, Message-Authenticator, Access-Challenge for MFA).
// Standard library only: the RFC 2865 / 3579 packet format is small enough to show in full.
//
//	go run ./cmd/radius [login] [password]
//	go run ./cmd/radius --status
package main

import (
	"bufio"
	"crypto/hmac"
	"crypto/md5"
	"crypto/rand"
	"crypto/subtle"
	"encoding/binary"
	"errors"
	"fmt"
	"net"
	"os"
	"slices"
	"strings"
	"time"

	"github.com/nexid/nexid/examples/go/internal/nexid"
)

const (
	accessRequest   = 1
	accessAccept    = 2
	accessReject    = 3
	accessChallenge = 11
	statusServer    = 12

	attrUserName             = 1
	attrUserPassword         = 2
	attrFilterID             = 11
	attrReplyMessage         = 18
	attrState                = 24
	attrClass                = 25
	attrNASIdentifier        = 32
	attrMessageAuthenticator = 80
)

var codeNames = map[byte]string{accessAccept: "Access-Accept", accessReject: "Access-Reject", accessChallenge: "Access-Challenge"}

type attribute struct {
	Type  byte
	Value []byte
}

type request struct {
	code          byte
	identifier    byte
	authenticator [16]byte
	attributes    []attribute
	secret        []byte
}

func newRequest(code byte, secret []byte) *request {
	r := &request{code: code, secret: secret}
	var id [1]byte
	_, _ = rand.Read(id[:])
	r.identifier = id[0]
	_, _ = rand.Read(r.authenticator[:])
	return r
}

func (r *request) add(t byte, value []byte) *request {
	if len(value) > 253 {
		panic("a RADIUS attribute holds at most 253 bytes")
	}
	r.attributes = append(r.attributes, attribute{t, value})
	return r
}

// addPassword hides User-Password with the shared secret and the request authenticator (RFC 2865 §5.2).
func (r *request) addPassword(password string) *request {
	if len(password) > 128 {
		panic("a PAP password is at most 128 bytes")
	}
	padded := make([]byte, max(16, (len(password)+15)/16*16))
	copy(padded, password)
	hidden := make([]byte, 0, len(padded))
	previous := r.authenticator[:]
	for i := 0; i < len(padded); i += 16 {
		sum := md5.Sum(append(append([]byte{}, r.secret...), previous...))
		block := make([]byte, 16)
		for j := range block {
			block[j] = padded[i+j] ^ sum[j]
		}
		hidden = append(hidden, block...)
		previous = block
	}
	return r.add(attrUserPassword, hidden)
}

// encode puts Message-Authenticator first (BlastRADIUS, CVE-2024-3596): HMAC-MD5 over the whole packet.
func (r *request) encode() []byte {
	all := append([]attribute{{attrMessageAuthenticator, make([]byte, 16)}}, r.attributes...)
	var body []byte
	for _, a := range all {
		body = append(body, a.Type, byte(len(a.Value)+2))
		body = append(body, a.Value...)
	}
	packet := make([]byte, 20, 20+len(body))
	packet[0], packet[1] = r.code, r.identifier
	binary.BigEndian.PutUint16(packet[2:], uint16(20+len(body)))
	copy(packet[4:20], r.authenticator[:])
	packet = append(packet, body...)
	mac := hmac.New(md5.New, r.secret)
	mac.Write(packet)
	copy(packet[22:38], mac.Sum(nil))
	return packet
}

// decode verifies the Response Authenticator and the Message-Authenticator against the request. ok is false for an
// answer to another request (a late retransmission).
func decode(data []byte, r *request) (code byte, attributes []attribute, ok bool, err error) {
	if len(data) < 20 {
		return 0, nil, false, errors.New("RADIUS packet too short")
	}
	length := int(binary.BigEndian.Uint16(data[2:4]))
	if length < 20 || length > len(data) {
		return 0, nil, false, errors.New("invalid RADIUS length")
	}
	if data[1] != r.identifier {
		return 0, nil, false, nil
	}
	check := append(append(append([]byte{}, data[:4]...), r.authenticator[:]...), data[20:length]...)
	expected := md5.Sum(append(append([]byte{}, check...), r.secret...))
	if subtle.ConstantTimeCompare(expected[:], data[4:20]) != 1 {
		return 0, nil, false, errors.New("Response Authenticator mismatch: wrong shared secret?")
	}
	macOffset := -1
	for offset := 20; offset+2 <= length; {
		t, size := data[offset], int(data[offset+1])
		if size < 2 || offset+size > length {
			return 0, nil, false, errors.New("malformed attribute")
		}
		if t == attrMessageAuthenticator {
			macOffset = offset + 2
		}
		attributes = append(attributes, attribute{t, data[offset+2 : offset+size]})
		offset += size
	}
	if macOffset < 0 {
		return 0, nil, false, errors.New("response without Message-Authenticator")
	}
	signed := append([]byte{}, check...)
	copy(signed[macOffset:macOffset+16], make([]byte, 16))
	mac := hmac.New(md5.New, r.secret)
	mac.Write(signed)
	if !hmac.Equal(mac.Sum(nil), data[macOffset:macOffset+16]) {
		return 0, nil, false, errors.New("Message-Authenticator mismatch")
	}
	return data[0], attributes, true, nil
}

// send waits for the matching response, retransmitting the same packet up to 3 times (3 s each).
func send(r *request, address string) (byte, []attribute) {
	conn, err := net.Dial("udp", address)
	if err != nil {
		fail(err)
	}
	defer conn.Close()
	packet := r.encode()
	buffer := make([]byte, 4096)
	for attempt := 1; attempt <= 3; attempt++ {
		if _, err := conn.Write(packet); err != nil {
			fail(err)
		}
		_ = conn.SetReadDeadline(time.Now().Add(3 * time.Second))
		for {
			n, err := conn.Read(buffer)
			if err != nil {
				fmt.Printf("  no answer from %s (attempt %d/3)\n", address, attempt)
				break
			}
			code, attributes, ok, err := decode(buffer[:n], r)
			if err != nil {
				fail(err)
			}
			if ok {
				return code, attributes
			}
		}
	}
	fail(fmt.Errorf("no answer from %s. Is this address registered as a RADIUS client (NAS) with the same secret?", address))
	return 0, nil
}

func values(attributes []attribute, t byte) []string {
	var out []string
	for _, a := range attributes {
		if a.Type == t {
			out = append(out, string(a.Value))
		}
	}
	return out
}

func main() {
	address := net.JoinHostPort(nexid.Optional("NEXID_RADIUS_HOST", "127.0.0.1"), nexid.Optional("NEXID_RADIUS_PORT", "1812"))
	secret := []byte(nexid.Required("NEXID_RADIUS_SECRET"))
	nas := []byte("nexid-examples")

	if slices.Contains(os.Args[1:], "--status") {
		code, _ := send(newRequest(statusServer, secret).add(attrNASIdentifier, nas), address)
		fmt.Println("Status-Server →", name(code))
		exit(code)
	}
	login, password := "alice@acme.test", ""
	if len(os.Args) > 1 {
		login = os.Args[1]
	}
	if len(os.Args) > 2 {
		password = os.Args[2]
	} else {
		password = nexid.Required("EXAMPLE_USER_PASSWORD")
	}

	fmt.Printf("Access-Request for %s to %s\n", login, address)
	code, attributes := send(newRequest(accessRequest, secret).add(attrUserName, []byte(login)).add(attrNASIdentifier, nas).addPassword(password), address)
	stdin := bufio.NewReader(os.Stdin)
	for code == accessChallenge {
		fmt.Println("Access-Challenge:", strings.Join(values(attributes, attrReplyMessage), " "))
		otp := nexid.Optional("RADIUS_OTP", "")
		if otp == "" {
			fmt.Print("Code: ")
			line, _ := stdin.ReadString('\n')
			otp = strings.TrimSpace(line)
		}
		next := newRequest(accessRequest, secret).add(attrUserName, []byte(login)).add(attrNASIdentifier, nas).addPassword(otp)
		if state := values(attributes, attrState); len(state) > 0 {
			next.add(attrState, []byte(state[0]))
		}
		code, attributes = send(next, address)
	}
	fmt.Println(name(code))
	for _, a := range []struct {
		label string
		t     byte
	}{{"Reply-Message", attrReplyMessage}, {"Filter-Id", attrFilterID}, {"Class", attrClass}} {
		for _, v := range values(attributes, a.t) {
			fmt.Printf("  %s: %s\n", a.label, v)
		}
	}
	exit(code)
}

func name(code byte) string {
	if n, ok := codeNames[code]; ok {
		return n
	}
	return fmt.Sprintf("code %d", code)
}

func exit(code byte) {
	if code == accessAccept {
		os.Exit(0)
	}
	os.Exit(1)
}

func fail(err error) {
	fmt.Fprintln(os.Stderr, err)
	os.Exit(1)
}
