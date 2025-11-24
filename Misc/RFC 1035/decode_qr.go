package main

import (
	"bytes"
	"fmt"
	"image"
	_ "image/jpeg"
	"image/png"
	"log"
	"os"

	"github.com/liyue201/goqr"
)

func main() {
	f, err := os.Open("remote_flag.png")
	if err != nil {
		log.Fatalf("open: %v", err)
	}
	defer f.Close()

	img, err := png.Decode(f)
	if err != nil {
		log.Fatalf("decode: %v", err)
	}

	// Ensure we pass an image.Image as expected by Recognize.
	var buf bytes.Buffer
	if err := png.Encode(&buf, img); err != nil {
		log.Fatalf("re-encode: %v", err)
	}
	decoded, _, err := image.Decode(bytes.NewReader(buf.Bytes()))
	if err != nil {
		log.Fatalf("re-decode: %v", err)
	}

	codes, err := goqr.Recognize(decoded)
	if err != nil {
		log.Fatalf("decode qr: %v", err)
	}

	if len(codes) == 0 {
		log.Fatalf("no QR codes found")
	}

	for _, c := range codes {
		fmt.Println(string(c.Payload))
	}
}
