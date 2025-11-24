package main

import (
	"bytes"
	"log"
	"os"

	"github.com/miekg/dns"
)

func isDigit(b byte) bool { return b >= '0' && b <= '9' }

func isDDD(s string) bool {
	return len(s) >= 3 && isDigit(s[0]) && isDigit(s[1]) && isDigit(s[2])
}

func dddToByte(s string) byte {
	return byte((s[0]-'0')*100 + (s[1]-'0')*10 + (s[2]-'0'))
}

func decodeEscaped(s string) []byte {
	out := make([]byte, 0, len(s))
	for i := 0; i < len(s); {
		if s[i] != '\\' {
			out = append(out, s[i])
			i++
			continue
		}
		if i+1 >= len(s) {
			break
		}
		// Try \DDD first.
		if len(s)-i >= 4 && isDDD(s[i+1:]) {
			out = append(out, dddToByte(s[i+1:]))
			i += 4
		} else {
			// RFC 1035 quoted character.
			out = append(out, s[i+1])
			i += 2
		}
	}
	return out
}

func main() {
	const server = "challs.glacierctf.com:13381"
	const name = "flag.example.com."

	c := &dns.Client{
		Net: "tcp",
	}

	m := new(dns.Msg)
	m.Id = dns.Id()
	m.RecursionDesired = true
	m.Question = []dns.Question{
		{
			Name:   name,
			Qtype:  dns.TypeTXT,
			Qclass: dns.ClassINET,
		},
	}

	r, _, err := c.Exchange(m, server)
	if err != nil {
		log.Fatalf("exchange error: %v", err)
	}

	if r.Rcode != dns.RcodeSuccess {
		log.Fatalf("dns error: %s", dns.RcodeToString[r.Rcode])
	}

	var buf bytes.Buffer

	for _, ans := range r.Answer {
		if t, ok := ans.(*dns.TXT); ok {
			for _, s := range t.Txt {
				buf.Write(decodeEscaped(s))
			}
		}
	}

	if buf.Len() == 0 {
		log.Fatalf("no TXT data found")
	}

	if err := os.WriteFile("remote_flag.png", buf.Bytes(), 0644); err != nil {
		log.Fatalf("writing png failed: %v", err)
	}
}
