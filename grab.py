from pathlib import Path
from sys import argv
from os.path import basename
def concatenate_py_files(directory_path, output_filename="combined_code.txt", recursive=True):
    """
    Concatenates all .py files in a given directory into a single .txt file.
    
    :param directory_path: Path to the target directory.
    :param output_filename: Name of the resulting .txt file.
    :param recursive: If True, searches subdirectories as well.
    """
    dir_path = Path(directory_path)
    
    # Verify the directory exists
    if not dir_path.is_dir():
        print(f"Error: '{directory_path}' is not a valid directory.")
        return

    # Find all .py files (recursive or top-level only)
    search_pattern = "**/*.py" if recursive else "*.py"
    py_files = sorted(dir_path.glob(search_pattern))

    if not py_files:
        print(f"No .py files found in '{directory_path}'.")
        return

    print(f"Found {len(py_files)} Python file(s). Starting concatenation...")

    # Write to the output file
    with open(output_filename, "w", encoding="utf-8") as outfile:
        for file_path in py_files:
            # Prevent the script from reading its own output if it's in the same folder
            if file_path.resolve() == Path(output_filename).resolve():
                continue
                
            # Add a clear separator header for readability
            outfile.write(f"\n{'='*80}\n")
            outfile.write(f"FILE: {file_path.relative_to(dir_path)}\n")
            outfile.write(f"{'='*80}\n\n")
            
            try:
                # 'errors="replace"' ensures the script won't crash on unreadable characters
                with open(file_path, "r", encoding="utf-8", errors="replace") as infile:
                    if file_path.name != basename(argv[0]):
                        outfile.write(infile.read())
                        print(f"Successfully added: {file_path.name}")
            except Exception as e:
                print(f"Skipped {file_path.name} due to an error: {e}")

    print(f"\nDone! All contents saved to '{Path(output_filename).resolve()}'.")

if __name__ == "__main__":
    # Prompt user for the directory path
    if len(argv) > 1:
        target_directory = argv[1]
    else:
        target_directory = '.'
    concatenate_py_files(target_directory)