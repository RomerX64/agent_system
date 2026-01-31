import os
import re
import subprocess
import logging
import sys

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

# Use absolute paths to avoid confusion
BASE_DIR = os.getcwd() # Should be c:\Users\tomir\OneDrive\Desktop\projects\agent_system
DOC_DIR = os.path.join(BASE_DIR, 'doc')
DIAGRAMS_DIR = os.path.join(DOC_DIR, 'diagrams')
ASSETS_DIR = os.path.join(DOC_DIR, 'assets')

def slugify(text):
    return re.sub(r'[^a-z0-9]+', '_', text.lower()).strip('_')

def process_file(filename):
    filepath = os.path.join(DOC_DIR, filename)
    logging.info(f"Processing {filepath}...")
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    lines = content.split('\n')
    new_lines = []
    
    current_header = "diagram"
    in_mermaid = False
    mermaid_lines = []
    diagram_count = 0
    
    modified = False

    for line in lines:
        stripped = line.strip()
        
        # Track headers for naming
        if stripped.startswith('#'):
            header_text = stripped.lstrip('#').strip()
            if header_text:
                current_header = slugify(header_text)
                if len(current_header) > 30: # truncate if too long
                    current_header = current_header[:30]
        
        if stripped.startswith('```mermaid'):
            in_mermaid = True
            mermaid_lines = []
            modified = True
            continue
            
        if in_mermaid:
            if stripped.startswith('```'):
                in_mermaid = False
                diagram_count += 1
                
                # Define names
                # Name format: filename_header_index
                clean_filename = filename.replace('.md', '')
                diagram_name = f"{clean_filename}_{current_header}_{diagram_count}"
                mmd_filename = f"{diagram_name}.mmd"
                png_filename = f"{diagram_name}.png"
                
                mmd_path = os.path.join(DIAGRAMS_DIR, mmd_filename)
                png_path = os.path.join(ASSETS_DIR, png_filename)
                
                # Write mmd file
                with open(mmd_path, 'w', encoding='utf-8') as f_mmd:
                    f_mmd.write('\n'.join(mermaid_lines))
                
                logging.info(f"Generated source: {mmd_path}")

                # Run mmdc
                # Uses npx. Assuming network is available or package is cached.
                # -b transparent for better look in dark/light mode
                cmd = f"npx -y @mermaid-js/mermaid-cli -i \"{mmd_path}\" -o \"{png_path}\" -b transparent"
                logging.info(f"Running conversion: {cmd}")
                
                try:
                    # Capture output to avoid cluttering unless error
                    result = subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)
                    logging.info(f"Successfully generated {png_filename}")
                    
                    # Add image link and source link
                    # Relative path from doc/file.md to doc/assets/image.png is ./assets/image.png
                    new_lines.append(f"![Diagrama: {diagram_name}](./assets/{png_filename})")
                    # new_lines.append(f"\n*[Fuente del diagrama](./diagrams/{mmd_filename})*") 
                    
                except subprocess.CalledProcessError as e:
                    logging.error(f"Failed to generate image for {diagram_name}")
                    logging.error(f"STDERR: {e.stderr}")
                    logging.error(f"STDOUT: {e.stdout}")
                    
                    # Fallback: keep code block but mark as error
                    new_lines.append(f"<!-- Generation Failed for {diagram_name} -->")
                    new_lines.append("```mermaid")
                    new_lines.extend(mermaid_lines)
                    new_lines.append("```")
                
            else:
                mermaid_lines.append(line)
        else:
            new_lines.append(line)

    # Write back only if modified
    if modified:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write('\n'.join(new_lines))
        logging.info(f"Updated {filename}")
    else:
        logging.info(f"No changes for {filename}")

def main():
    if not os.path.exists(DOC_DIR):
        logging.error(f"Directory {DOC_DIR} not found.")
        return

    files = [f for f in os.listdir(DOC_DIR) if f.endswith('.md')]
    for file in files:
        if file == 'README.md': continue # Skip if needed, but user said doc/
        process_file(file)

if __name__ == '__main__':
    main()
