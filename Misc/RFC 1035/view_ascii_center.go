package main

import (
	"fmt"
	"image/png"
	"log"
	"os"
)

func main() {
	f, err := os.Open("remote_flag.png")
	if err != nil {
		log.Fatalf("open png: %v", err)
	}
	defer f.Close()

	img, err := png.Decode(f)
	if err != nil {
		log.Fatalf("decode png: %v", err)
	}

	b := img.Bounds()
	w, h := b.Dx(), b.Dy()

	const scaleX = 2
	const scaleY = 2

	charset := " .:-=+*#%@"
	clen := float64(len(charset) - 1)

	yStart := b.Min.Y + h/3
	yEnd := b.Min.Y + 2*h/3

	for y := yStart; y < yEnd; y += scaleY {
		for x := b.Min.X; x < b.Max.X; x += scaleX {
			c := img.At(x, y)
			r, g, b2, _ := c.RGBA()
			lum := (0.299*float64(r) + 0.587*float64(g) + 0.114*float64(b2)) / 65535.0
			idx := int(lum * clen)
			if idx < 0 {
				idx = 0
			}
			if idx > len(charset)-1 {
				idx = len(charset) - 1
			}
			fmt.Printf("%c", charset[idx])
		}
		fmt.Println()
	}

	_ = w
}

