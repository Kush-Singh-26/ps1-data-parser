package cmd

import (
	"flag"
	"fmt"
	// "io/fs"
	"os"
	"path/filepath"
	"strings"
)

type Config struct {
	Source     string
	OutputPath string
	Augment    bool
}

func ParseFlags() Config {
	var cfg Config

	// Arguments: pointer to variable, flag name, default value, description.
	flag.StringVar(&cfg.Source, "source", "/.PowerShell-Docs", "path to local repository")
	flag.StringVar(&cfg.OutputPath, "output", "./data/powershell_pairs.jsonl", "path to save the output JSONL file")
	flag.BoolVar(&cfg.Augment, "augment", false, "Enable data augmentation")

	flag.Parse()
	return cfg
}

func FindMarkdownFiles(root string) ([]string, error) {
	var files []string

	err := filepath.WalkDir(root, func(path string, d os.DirEntry, err error) error {
		if err != nil {
			fmt.Printf("Warning : error accessing path %q : %v\n", path, err)
			return nil
		}

		if !d.IsDir() && strings.HasSuffix(strings.ToLower(d.Name()), ".md") {
			if d.Name() != "toc.md" {
				files = append(files, path)
			}
		}
		return nil
	})

	return files, err
}
