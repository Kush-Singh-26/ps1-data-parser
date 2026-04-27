package parser

import (
	"fmt"
	"os"

	"github.com/yuin/goldmark"
	"github.com/yuin/goldmark/ast"
	"github.com/yuin/goldmark/extension"
	"github.com/yuin/goldmark/text"
)

func ParseMarkdown(filepath string) (ast.Node, []byte, error) {
	source, err := os.ReadFile(filepath)
	if err != nil {
		return nil, nil, fmt.Errorf("failed to read file : %w", err)
	}

	md := goldmark.New(
		goldmark.WithExtensions(extension.GFM),
	)

	reader := text.NewReader(source)
	doc := md.Parser().Parse(reader)

	return doc, source, nil
}
