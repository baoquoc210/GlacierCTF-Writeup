package main

import (
	"fmt"
	"image"
	"image/png"
	"log"
	"os"
	"strings"
)

func bitsToString(bits []byte) string {
	var out []byte
	for i := 0; i+7 < len(bits); i += 8 {
		var v byte
		for j := 0; j < 8; j++ {
			v = (v << 1) | (bits[i+j] & 1)
		}
		if v == 0 {
			continue
		}
		out = append(out, v)
	}
	return string(out)
}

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

	b := img.Bounds()
	fmt.Printf("size: %dx%d\n", b.Dx(), b.Dy())

	pal, ok := img.(*image.Paletted)
	if !ok {
		log.Fatalf("image is not paletted, got %T", img)
	}
	fmt.Printf("palette length: %d, pix len: %d\n", len(pal.Palette), len(pal.Pix))

	for bit := 0; bit < 3; bit++ {
		var bits []byte
		for _, v := range pal.Pix {
			bits = append(bits, (v>>bit)&1)
		}
		s := bitsToString(bits)
		fmt.Printf("bit plane %d: len=%d\n", bit, len(s))
		if idx := strings.Index(s, "gctf{"); idx != -1 {
			fmt.Printf("  found flag at index %d: %.60q\n", idx, s[idx:idx+60])
		}
	}

	// Try reading LSBs from palette colors themselves.
	var palBits []byte
	for _, c := range pal.Palette {
		r, g, b, _ := c.RGBA()
		palBits = append(palBits, byte(r>>8)&1, byte(g>>8)&1, byte(b>>8)&1)
	}
	palMsg := bitsToString(palBits)
	fmt.Printf("palette LSB message (RGB bits): %q\n", palMsg)
}

func min(a, b int) int {
	if a < b {
		return a
	}
	return b
}
