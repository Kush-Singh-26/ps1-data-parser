package augment

import (
	"fmt"
	"regexp"
	"strings"

	"ps_parser/extractor"
)

// Synonyms map: Key is the word to find, Values are the variations to generate
var synonyms = map[string][]string{
	"get":      {"retrieve", "fetch", "display", "list"},
	"all":      {"every", "the complete set of"},
	"running":  {"active", "currently executing"},
	"computer": {"machine", "system"},
}

// cmdletPattern matches PowerShell cmdlet verb-noun pattern (e.g., Get-Process, Set-Item)
var cmdletPattern = regexp.MustCompile(`\b[A-Za-z]+-[A-Za-z]+\b`)

// maskCmdlets replaces cmdlet names with placeholders to prevent synonym replacement hitting them
func maskCmdlets(text string) (string, map[string]string) {
	placeholders := make(map[string]string)
	counter := 0

	result := cmdletPattern.ReplaceAllStringFunc(text, func(match string) string {
		placeholder := fmt.Sprintf("__CMDLET_%d__", counter)
		placeholders[placeholder] = match
		counter++
		return placeholder
	})
	return result, placeholders
}

// restoreCmdlets puts cmdlet names back
func restoreCmdlets(text string, placeholders map[string]string) string {
	for placeholder, original := range placeholders {
		text = strings.ReplaceAll(text, placeholder, original)
	}
	return text
}

// Augment takes a single training pair and returns a slice containing
// the original pair PLUS several new variations.
func Augment(pair extractor.TrainingPair) []extractor.TrainingPair {
	// Always start by keeping the original, unmodified pair
	results := []extractor.TrainingPair{pair}

	// Mask cmdlet names before synonym replacement
	maskedInstruction, placeholders := maskCmdlets(pair.Instruction)

	// Iterate through our dictionary of synonyms
	for word, replacements := range synonyms {
		// Create a case-insensitive regex for the exact word boundary
		// e.g., (?i)\bget\b
		re := regexp.MustCompile(`(?i)\b` + word + `\b`)

		// If the word exists in the masked instruction...
		if re.MatchString(maskedInstruction) {
			for _, replacement := range replacements {
				// Create a new instruction with the word swapped out
				newMasked := re.ReplaceAllString(maskedInstruction, replacement)

				// Restore cmdlet names
				newInstruction := restoreCmdlets(newMasked, placeholders)

				// Capitalize the first letter just to keep the dataset tidy
				if len(newInstruction) > 0 {
					newInstruction = strings.ToUpper(string(newInstruction[0])) + newInstruction[1:]
				}

				// Append the new variation to our results
				results = append(results, extractor.TrainingPair{
					Instruction: newInstruction,
					Response:    pair.Response, // DO NOT TOUCH THE CODE!
					Source:      pair.Source,
				})
			}

			// We break after finding the FIRST match.
			break
		}
	}

	return results
}
