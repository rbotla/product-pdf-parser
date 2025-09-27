#!/usr/bin/env python3
"""
Example usage of the Product PDF Parser

This script demonstrates how to use the ProductPDFParser to extract
product information from PDF files.
"""

from product_pdf_parser import ProductPDFParser
import sys


def demo_parser(pdf_path: str):
    """Demonstrate the parser functionality."""

    print("=== Product PDF Parser Demo ===\n")

    try:
        # Initialize the parser
        print(f"Loading PDF: {pdf_path}")
        parser = ProductPDFParser(pdf_path)

        # Parse just the first few pages for demo
        print("\nParsing first 5 pages...")
        products = parser.parse_range(start_page=0, end_page=5)

        if not products:
            print("No product pages found in the first 5 pages.")
            print("Try increasing the range or check if the PDF contains product information.")
            return

        # Display results
        print(f"\nFound {len(products)} product(s):\n")

        for i, product in enumerate(products, 1):
            print(f"--- Product {i} (Page {product.page_number}) ---")
            print(f"Name: {product.product_name}")
            print(f"Description: {product.product_description[:100]}..." if len(product.product_description) > 100 else f"Description: {product.product_description}")

            if product.previous_name:
                print(f"Previous Name: {product.previous_name}")

            if product.differentiators:
                print(f"Differentiators: {len(product.differentiators)} items")

            if product.target_prospects["bullet_points"]:
                print(f"Target Prospects: {len(product.target_prospects['bullet_points'])} items")

            if product.competitors:
                print(f"Competitors: {', '.join(product.competitors[:3])}..." if len(product.competitors) > 3 else f"Competitors: {', '.join(product.competitors)}")

            print()

        # Save results
        output_file = "demo_output.json"
        parser.save_to_json(products, output_file)

        # Generate summary
        summary = parser.get_summary(products)
        print("=== Summary ===")
        print(f"Total products: {summary['total_products']}")
        print(f"Pages processed: {summary['pages_with_products']}")
        print(f"Output saved to: {output_file}")

    except FileNotFoundError:
        print(f"Error: PDF file not found: {pdf_path}")
        print("Please provide a valid path to a PDF file.")
    except Exception as e:
        print(f"Error: {e}")


def main():
    """Main function for command line usage."""
    if len(sys.argv) != 2:
        print("Usage: python example_usage.py <pdf_path>")
        print("\nThis script will parse the first 5 pages of your PDF")
        print("and demonstrate the parser functionality.")
        sys.exit(1)

    pdf_path = sys.argv[1]
    demo_parser(pdf_path)


if __name__ == "__main__":
    main()