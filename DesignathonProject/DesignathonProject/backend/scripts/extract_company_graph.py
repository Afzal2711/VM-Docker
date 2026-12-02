"""Extracts the company graph from the handbook PDF and control register XLSX,
writes the extracted JSON, and checks it against the authoring source.

Run from the backend folder: python -m scripts.extract_company_graph
"""

import sys

from config import settings
from scripts.company_content import build_graph
from services.company_doc_extractor import extract_company_graph
from services.graph_comparison_service import compare_graphs
from services.graph_file_service import save_graph


def main() -> int:
    graph = extract_company_graph(settings.handbook_pdf_path, settings.control_register_path)
    output = save_graph(graph, settings.extracted_graph_path)
    print(f"Wrote {output}: {len(graph['nodes'])} nodes, {len(graph['relationships'])} relationships")

    differences = compare_graphs(build_graph(), graph)
    if differences:
        print(f"Round-trip check FAILED with {len(differences)} difference(s):")
        for difference in differences:
            print(f"  - {difference}")
        return 1

    print("Round-trip check passed: the extracted graph matches the documents' source content.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
