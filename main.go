package main

import (
	"fmt"
	"log"
	"sync"

	"ps_parser/augment"
	"ps_parser/cmd"
	"ps_parser/extractor"
	"ps_parser/output"
	"ps_parser/parser" // Import our new package
)

func main() {
	cfg := cmd.ParseFlags()

	fmt.Println("--- PowerShell Dataset Builder ---")
	if cfg.Augment {
		fmt.Println("Data Augmentation: ENABLED")
	}

	files, err := cmd.FindMarkdownFiles(cfg.Source)
	if err != nil {
		log.Fatalf("Fatal error scanning directory: %v", err)
	}

	if len(files) == 0 {
		fmt.Println("No markdown files found.")
		return
	}
	fmt.Printf("Found %d files. Starting concurrent extraction...\n", len(files))

	var allPairs []extractor.TrainingPair
	var wg sync.WaitGroup
	var mu sync.Mutex

	for _, file := range files {
		wg.Add(1)

		go func(f string) {
			defer wg.Done()

			doc, sourceBytes, err := parser.ParseMarkdown(f)
			if err != nil {
				log.Printf("Warning: Failed to parse %s: %v\n", f, err)
				return
			}

			// 1. Extract the raw pairs
			filePairs := extractor.ExtractPairs(doc, sourceBytes, f)

			// 2. NEW: Apply augmentation if the flag is set
			var finalPairsForFile []extractor.TrainingPair

			if cfg.Augment {
				for _, pair := range filePairs {
					// Pass it through our augmenter (returns 1 original + N variations)
					augmented := augment.Augment(pair)
					finalPairsForFile = append(finalPairsForFile, augmented...)
				}
			} else {
				// If not augmenting, just use the raw pairs
				finalPairsForFile = filePairs
			}

			// 3. Lock the Mutex and append to the master slice
			mu.Lock()
			allPairs = append(allPairs, finalPairsForFile...)
			mu.Unlock()

		}(file)
	}

	wg.Wait()

	fmt.Printf("Successfully extracted %d training pairs.\n", len(allPairs))

	fmt.Printf("Writing output to %s...\n", cfg.OutputPath)
	err = output.WriteJSONL(allPairs, cfg.OutputPath)
	if err != nil {
		log.Fatalf("Fatal error writing JSONL: %v", err)
	}

	fmt.Println("Done! Dataset generation complete.")
}
