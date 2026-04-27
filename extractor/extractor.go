package extractor

import (
	"bytes"
	"path/filepath"
	"regexp"
	"strings"

	"github.com/yuin/goldmark/ast"
)

// TrainingPair is the final JSON structure for dataset.
type TrainingPair struct {
	Instruction string `json:"instruction"`
	Response    string `json:"response"`
	Source      string `json:"source"`
}

var promptRegex = regexp.MustCompile(`(?m)^PS[> ].*`)
var separatorRegex = regexp.MustCompile(`(?m)^[-=]{3,}.*`)

// filterOutputLines removes PowerShell output that's mixed into code blocks
func filterOutputLines(code string) string {
	var commandLines []string
	lines := strings.Split(code, "\n")

	for _, line := range lines {
		trimmed := strings.TrimSpace(line)

		// Skip empty lines at the start/end
		if trimmed == "" {
			continue
		}

		// Skip PowerShell prompt lines (output)
		if promptRegex.MatchString(trimmed) {
			continue
		}

		// Skip output table headers/separator lines
		if separatorRegex.MatchString(trimmed) {
			continue
		}

		// Heuristic: If it looks like a typical table row (starts with spaces and no PS symbols)
		// we skip it, unless it's a known continuation pattern.
		if strings.HasPrefix(line, "    ") && !strings.HasPrefix(trimmed, "$") && !strings.HasPrefix(trimmed, "#") && !strings.Contains(trimmed, "|") && !strings.Contains(trimmed, "=") {
			continue
		}

		commandLines = append(commandLines, line)
	}

	return strings.Join(commandLines, "\n")
}

// ExtractPairs walks the AST and pulls out instruction/response pairs.
// It now handles both cmdlet docs and about_ topics.
func ExtractPairs(doc ast.Node, source []byte, filePath string) []TrainingPair {
	var pairs []TrainingPair
	var inExamples bool
	var lastHeadingText string
	var precedingParagraph string

	fileName := filepath.Base(filePath)
	isAboutTopic := strings.HasPrefix(strings.ToLower(fileName), "about_")

	ast.Walk(doc, func(n ast.Node, entering bool) (ast.WalkStatus, error) {
		if !entering {
			return ast.WalkContinue, nil
		}

		switch v := n.(type) {
		case *ast.Heading:
			headingText := extractRawText(v, source)
			trimmedHeading := strings.TrimSpace(headingText)
			upperHeading := strings.ToUpper(trimmedHeading)

			if v.Level == 2 {
				// Match "EXAMPLES" or "Examples"
				if upperHeading == "EXAMPLES" {
					inExamples = true
				} else {
					// In about_ topics, examples might be scattered or under a specific section
					// For now, we still prefer "Examples" sections if they exist
					if isAboutTopic && upperHeading == "EXAMPLES" {
						inExamples = true
					} else if !isAboutTopic {
						inExamples = false
					}
				}
			}

			if v.Level == 3 {
				lastHeadingText = trimmedHeading
			}

		case *ast.Paragraph:
			// Store preceding paragraph as fallback instruction for about_ topics
			precedingParagraph = extractRawText(v, source)

		case *ast.FencedCodeBlock:
			// In about_ topics, examples might be scattered, so we're more lenient.
			// In cmdlet docs, we strictly follow the ## EXAMPLES section.
			if !isAboutTopic && !inExamples {
				return ast.WalkContinue, nil
			}

			lang := strings.ToLower(string(v.Language(source)))
			// Skip "Syntax" and "Output" blocks
			if lang == "syntax" || lang == "output" {
				return ast.WalkContinue, nil
			}
			code := extractRawText(v, source)

			// Determine instruction
			instruction := lastHeadingText
			if isAboutTopic && instruction == "" {
				instruction = precedingParagraph
			}

			if instruction == "" {
				// Fallback to filename if still empty
				instruction = strings.ReplaceAll(fileName, ".md", "")
			}

			// Clean instruction: split on ":" or "-" to remove "Example 1:" or "Example 1 -"
			cleanInstruction := instruction
			if idx := strings.IndexAny(instruction, ":-"); idx != -1 {
				cleanInstruction = strings.TrimSpace(instruction[idx+1:])
			}

			// If cleaning left it empty, revert to original
			if cleanInstruction == "" {
				cleanInstruction = instruction
			}

			// Clean code and filter output
			cleanCode := filterOutputLines(code)

			// Final validation: skip if it looks like pure syntax (contains <angle-brackets>)
			if strings.Contains(cleanCode, "<") && strings.Contains(cleanCode, ">") && !strings.Contains(cleanCode, "|") {
				return ast.WalkContinue, nil
			}

			if cleanInstruction != "" && cleanCode != "" {
				pairs = append(pairs, TrainingPair{
					Instruction: cleanInstruction,
					Response:    strings.TrimSpace(cleanCode),
					Source:      fileName,
				})
			}
		}

		return ast.WalkContinue, nil
	})

	return pairs
}

func extractRawText(n ast.Node, source []byte) string {
	var buf bytes.Buffer
	lines := n.Lines()
	for i := 0; i < lines.Len(); i++ {
		line := lines.At(i)
		buf.Write(line.Value(source))
	}
	// Normalize line endings: \r\n → \n
	result := buf.String()
	result = strings.ReplaceAll(result, "\r\n", "\n")
	result = strings.ReplaceAll(result, "\r", "\n")
	return result
}
