# Product PDF Parser

A robust Python parser for extracting structured product information from sales material PDFs. Designed to handle large PDFs (200+ pages) with automatic page filtering to skip blank or non-product pages.

## Features

- **Automatic Page Detection**: Intelligently identifies product pages and skips blank/sectional pages
- **Generic Section Extraction**: Adapts to different page layouts while maintaining structure
- **Structured Data Output**: Exports to JSON with well-defined schema
- **Batch Processing**: Efficiently processes large PDFs
- **Error Handling**: Robust error handling for malformed pages
- **Command Line Interface**: Easy-to-use CLI for batch operations

## Installation

1. Install required dependencies:
```bash
pip install -r requirements.txt
```

2. The parser is ready to use!

## Quick Start

### Command Line Usage

```bash
# Parse entire PDF
python product_pdf_parser.py sales_materials.pdf

# Parse specific page range
python product_pdf_parser.py sales_materials.pdf --start 10 --end 50

# Save to custom output file with summary
python product_pdf_parser.py sales_materials.pdf --output my_products.json --summary
```

### Python API Usage

```python
from product_pdf_parser import ProductPDFParser

# Initialize parser
parser = ProductPDFParser("sales_materials.pdf")

# Parse all pages
products = parser.parse_all()

# Parse specific range
products = parser.parse_range(start_page=0, end_page=50)

# Save results
parser.save_to_json(products, "output.json")

# Get summary
summary = parser.get_summary(products)
print(f"Found {summary['total_products']} products")
```

## Data Structure

Each product page is parsed into a structured `ProductInfo` object containing:

```python
{
    "page_number": 1,
    "product_name": "Business Office Performance Services",
    "product_description": "A customizable revenue cycle management...",
    "previous_name": "Technology-enabled Services",
    "differentiators": ["Through expertise, technology enablement..."],
    "product_capabilities": ["Accounts receivable (A/R) management", "..."],
    "market_trends": ["Average medical claim denial rate is up to 12%"],
    "provider_challenges": ["Tight labor market and the need for experienced..."],
    "what_to_listen_for": ["Challenges with recruitment, high turnover rates"],
    "questions_to_ask": ["How is your team dealing with workforce challenges?"],
    "target_prospects": {
        "description": "Mid-to-large hospital or health system...",
        "bullet_points": ["$200M+ revenue", "Providers considering..."]
    },
    "target_personas": {
        "decision_makers": ["Decision makers: VP, RCM; CFO; VP, Business Office"],
        "influencers": ["DirMgr, RCM; DirMgr, Billing or PFS"]
    },
    "related_products": ["AR Monitoring and Performance Services"],
    "competitors": ["Company A", "Company B"],
    "proof_points": {
        "content": "Increased average daily cash by 17%...",
        "bullet_points": ["Increased average daily cash by 17%"]
    },
    "pricing": {
        "content": "Contingency fee, Management fee...",
        "bullet_points": ["Contingency fee", "Management fee"]
    },
    "service_scope": "Managed services",
    "deployment_model": "Services",
    "ai_powered": false,
    "emr_dependent": true,
    "market_facing_content": {},
    "raw_text": "..." // Original extracted text
}
```

## Page Detection Logic

The parser uses multiple heuristics to identify product pages:

1. **Text Length**: Pages must have minimum text content (200+ characters)
2. **Section Count**: Must contain at least 3 expected sections
3. **Content Indicators**: Presence of key terms like "target prospects", "competitors", etc.
4. **Structure Analysis**: Validates page follows expected product layout

## Expected Sections

The parser looks for these sections (case-insensitive):

- Differentiators
- Product Capabilities
- Market trends
- Provider challenges
- What to listen for
- Questions to ask
- Target prospects
- Target personas
- Related Products
- Competitors
- Proof points
- Pricing
- Service Scope
- Deployment Model
- AI Powered
- EMR Dependent

## Example Output

Run the demo script to see the parser in action:

```bash
python example_usage.py your_pdf_file.pdf
```

This will parse the first 5 pages and show extracted information.

## Error Handling

The parser handles various edge cases:

- **Malformed PDFs**: Graceful error handling for corrupted files
- **Empty Pages**: Automatically skips pages with insufficient content
- **OCR Issues**: Cleans common text extraction artifacts
- **Missing Sections**: Continues processing even if some sections are missing
- **Encoding Issues**: Handles various text encodings properly

## Performance

- Processes ~200 page PDFs in under 30 seconds
- Memory efficient processing (doesn't load entire PDF into memory)
- Parallel processing potential for very large documents

## Customization

You can customize the parser behavior by modifying:

- `expected_sections`: Add/remove sections to look for
- `min_text_length`: Adjust minimum text threshold for page detection
- `min_sections_required`: Change minimum sections needed for product page detection
- Regex patterns for bullet points and section headers

## Troubleshooting

**No products found**:
- Check if PDF contains searchable text (not scanned images)
- Verify pages follow expected format
- Try lowering `min_sections_required` threshold

**Incorrect extraction**:
- Review `expected_sections` list for your specific PDF format
- Adjust regex patterns if needed
- Check raw text output for formatting issues

**Performance issues**:
- Process smaller page ranges for very large PDFs
- Consider implementing parallel processing for batch operations