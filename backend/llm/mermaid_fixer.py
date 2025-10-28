"""
Mermaid syntax error recovery and fixing utilities.
Handles common Mermaid syntax errors from LLM output.
"""

import re
import logging

logger = logging.getLogger(__name__)


class MermaidSyntaxFixer:
    """Fixes common Mermaid syntax errors from LLM output."""
    
    @staticmethod
    def fix_unmatched_parentheses(code: str) -> str:
        """Fix unmatched or incorrectly nested parentheses in node definitions."""
        original_code = code
        
        # Pattern 1: Fix [(" ... ")] to [" ... "] (remove inner parentheses)
        # This is the most common error from LLMs using parentheses inside square brackets
        pattern1_matches = re.findall(r'\[\("([^"]+)"\)\]', code)
        if pattern1_matches:
            logger.info(f"Fixing {len(pattern1_matches)} instances of [('text')] syntax")
        code = re.sub(r'\[\("([^"]+)"\)\]', r'["\1"]', code)
        code = re.sub(r"\[\('([^']+)'\)\]", r"['\1']", code)
        
        # Pattern 2: Fix [( ... )] without quotes to [ ... ]
        pattern2_matches = re.findall(r'\[\(([^\)]+)\)\]', code)
        if pattern2_matches:
            logger.info(f"Fixing {len(pattern2_matches)} instances of [(text)] syntax")
        code = re.sub(r'\[\(([^\)]+)\)\]', r'[\1]', code)
        
        # Pattern 3: Fix double/triple parentheses like [(( ... ))] to [" ... "]
        pattern3_matches = re.findall(r'\[\(\(([^\)]+)\)\)\]', code)
        if pattern3_matches:
            logger.info(f"Fixing {len(pattern3_matches)} instances of [((text))] syntax")
        code = re.sub(r'\[\(\(([^\)]+)\)\)\]', r'["\1"]', code)
        
        # Pattern 4: Fix any remaining [( combinations that might slip through
        # Match node_id[( and convert to node_id["
        code = re.sub(r'(\w+)\[\(', r'\1["', code)
        # Match )] at end and convert to "]
        code = re.sub(r'\)\](\s|$|-->|==>|-\.-|<--)', r'"\]\1', code)
        
        # Find nodes with mismatched brackets/parentheses
        # Pattern: node_id[content with unclosed paren]
        
        # Replace standalone opening parens in labels with escaped or quoted version
        def fix_label(match):
            prefix = match.group(1)  # node id and bracket type
            content = match.group(2)  # content
            suffix = match.group(3)   # closing bracket
            
            # Ensure content is properly quoted if it has special chars
            if '(' in content and ')' not in content:
                # Add closing paren or remove opening paren
                if not any(c in content for c in '"\''):
                    content = content.replace('(', '').strip()
            
            return f'{prefix}{content}{suffix}'
        
        # Fix node labels
        code = re.sub(r'(\w+\[)([^\]]+)(\])', fix_label, code)
        
        if code != original_code:
            logger.info("Successfully fixed parentheses syntax issues in Mermaid code")
        
        return code
    
    @staticmethod
    def fix_node_id_special_chars(code: str) -> str:
        """Fix node IDs that contain special characters."""
        # Node IDs should only be alphanumeric + underscore
        # Find patterns like: api/handler["label"] → api_handler["label"]
        
        lines = code.split('\n')
        fixed_lines = []
        
        for line in lines:
            # Find node definitions (ID followed by bracket)
            match = re.match(r'^(\s*)([a-zA-Z0-9_\-/.]+)([\[\(].*[\]\)].*)', line)
            if match:
                indent = match.group(1)
                node_id = match.group(2)
                rest = match.group(3)
                
                # Replace special chars in ID with underscore
                sanitized_id = re.sub(r'[^a-zA-Z0-9_]', '_', node_id)
                line = f'{indent}{sanitized_id}{rest}'
            
            fixed_lines.append(line)
        
        return '\n'.join(fixed_lines)
    
    @staticmethod
    def fix_triple_backticks(code: str) -> str:
        """Remove or fix triple backticks wrapping."""
        # Remove markdown code fence
        code = code.replace('```mermaid', '').replace('```', '')
        return code.strip()
    
    @staticmethod
    def fix_edge_labels(code: str) -> str:
        """Fix edge label formatting issues."""
        # Pattern: A -->| "label with spaces " | B (wrong)
        # Should be: A -->|"label"| B (correct)
        
        # Fix malformed edge labels where opening pipe is missing
        # Pattern: A -->"label"| B or A ==>"label"| B (WRONG)
        # Should be: A -->|"label"| B or A ==>|"label"| B (CORRECT)
        code = re.sub(r'((?:-->|==>|-\.->|<-->|<==|===))"([^"]*)"\|', r'\1|"\2"|', code)
        
        # Remove spaces inside edge label pipes
        code = re.sub(r'((?:-->|==>|-\.->|<-->|<==|===))\s*\|\s*"', r'\1|"', code)
        code = re.sub(r'"\s*\|\s*(?=\s)', r'"|', code)
        
        return code
    
    @staticmethod
    def fix_class_definitions(code: str) -> str:
        """Fix CSS class application syntax - convert ::: syntax to separate class statements."""
        lines = code.split('\n')
        fixed_lines = []
        class_statements = []
        
        for line in lines:
            # Find nodes with ::: followed by class names
            # Pattern: nodeId["label"]:::class1 class2 class3
            if ':::' in line:
                # Extract node ID and classes
                match = re.search(r'(\w+)([\[\(].*[\]\)]):::(.+?)($|\s*-->|\s*===|\s*\-\.)', line)
                if match:
                    node_id = match.group(1)
                    node_def = match.group(2)
                    classes_str = match.group(3).strip()
                    rest = match.group(4)
                    
                    # Replace spaces with commas in class list
                    classes = classes_str.replace(' ', ',')
                    
                    # Reconstruct line without ::: syntax
                    line = f'{node_id}{node_def}{rest}'.rstrip()
                    
                    # Add class statement
                    class_statements.append(f'class {node_id} {classes}')
            
            fixed_lines.append(line)
        
        # Add all class statements at the end
        if class_statements:
            fixed_lines.extend([''] + class_statements)
        
        return '\n'.join(fixed_lines)
    
    @staticmethod
    def fix_quote_issues(code: str) -> str:
        """Fix quote escaping and matching issues."""
        lines = code.split('\n')
        fixed_lines = []
        
        for line in lines:
            # Find unclosed quotes in node labels
            # Pattern: node["unclosed label
            if re.search(r'.*\["[^"]*$', line) and not line.rstrip().endswith('"'):
                # Try to close the quote
                if ']' in line:
                    # Insert closing quote before the bracket
                    line = re.sub(r'(\[".+?)(\])', r'\1"\2', line)
            
            fixed_lines.append(line)
        
        return '\n'.join(fixed_lines)
    
    @staticmethod
    def fix_common_syntax_errors(code: str) -> str:
        """Apply all fixes in order."""
        logger.info("Applying Mermaid syntax fixes...")
        
        # Order matters - apply more general fixes first
        code = MermaidSyntaxFixer.fix_triple_backticks(code)
        code = MermaidSyntaxFixer.remove_invalid_comments(code)
        code = MermaidSyntaxFixer.fix_node_id_special_chars(code)
        code = MermaidSyntaxFixer.fix_unmatched_parentheses(code)  # MOVED EARLIER - critical fix
        code = MermaidSyntaxFixer.fix_edge_labels(code)
        code = MermaidSyntaxFixer.fix_class_definitions(code)
        code = MermaidSyntaxFixer.fix_quote_issues(code)
        
        logger.info("Mermaid syntax fixes applied")
        return code.strip()
    
    @staticmethod
    def remove_invalid_comments(code: str) -> str:
        """Remove or fix invalid comment syntax that causes Mermaid parsing errors."""
        # Mermaid comments with %% sometimes cause parsing issues
        # Keep valid comments but fix ones with invalid syntax like %% ===
        lines = code.split('\n')
        fixed_lines = []
        
        for line in lines:
            # Remove direction statements inside subgraphs (they cause parse errors)
            if 'direction' in line.lower() and ('lr' in line.lower() or 'td' in line.lower() or 'tb' in line.lower()):
                # Skip this line - direction should only be at top level
                logger.debug(f"Removing invalid direction statement: {line.strip()}")
                continue
            
            # If line is a comment, make sure it's formatted correctly
            if '%%' in line:
                # Valid comment format: %% some text
                # Invalid: %% === text === (the = symbols after %% can cause issues)
                # Solution: Either remove the line or convert to proper comment
                
                # For now, remove comment-only lines that have problematic syntax
                comment_part = line.split('%%')[1]
                if '===' in comment_part or '---' in comment_part:
                    # This is a section header comment - remove it as Mermaid sometimes has issues
                    logger.debug(f"Removing problematic comment line: {line.strip()}")
                    continue
                
            fixed_lines.append(line)
        
        return '\n'.join(fixed_lines)
