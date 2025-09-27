"""
Product PDF Parser - A robust parser for extracting product information from sales materials.

This parser is designed to handle 200+ page PDFs with product information, automatically
detecting and skipping blank pages or pages that don't follow the expected product layout.
"""

import json
import re
from typing import Dict, List, Optional, Tuple, Union
import PyPDF2
import argparse
from pathlib import Path
from dataclasses import dataclass


@dataclass
class ProductInfo:
    """Data class for structured product information."""
    page_number: int
    product_name: str
    product_description: str
    previous_name: str
    differentiators: List[str]
    product_capabilities: List[str]
    market_trends: List[str]
    provider_challenges: List[str]
    what_to_listen_for: List[str]
    questions_to_ask: List[str]
    target_prospects: Dict[str, Union[str, List[str]]]
    target_personas: Dict[str, List[str]]
    related_products: List[str]
    competitors: List[str]
    proof_points: Dict[str, Union[str, List[str]]]
    pricing: Dict[str, Union[str, List[str]]]
    service_scope: str
    deployment_model: str
    ai_powered: Optional[bool]
    emr_dependent: Optional[bool]
    market_facing_content: Dict[str, str]
    raw_text: str


class ProductPDFParser:
    """
    A robust parser for extracting structured product information from PDF documents.

    Features:
    - Automatic page filtering to skip blank or non-product pages
    - Generic section detection that adapts to different page layouts
    - Structured data extraction with validation
    - Support for batch processing of large PDFs
    """

    def __init__(self, pdf_path: str):
        """Initialize the PDF parser with the path to the PDF file."""
        self.pdf_path = Path(pdf_path)
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        # Initialize all attributes before calling setup_pdf_reader
        self.pdf_reader = None

        # Dynamic section detection - will be populated during parsing
        self.detected_sections = set()
        self.common_sections = set()  # Sections that appear frequently across pages

        # Define patterns for content extraction
        self.bullet_pattern = r'^\s*[•·▪▫-]\s*(.+)'

        # Enhanced section header patterns for auto-detection
        self.section_header_patterns = [
            r'^([A-Z][A-Za-z\s]{2,25}):\s*$',  # "Section Name:"
            r'^([A-Z][A-Za-z\s]{2,25})\s*$',   # "Section Name" (standalone)
            r'^([A-Z][A-Z\s]{3,25})\s*$',      # "SECTION NAME" (all caps)
            r'^([A-Za-z][a-z\s]{3,25})\s*$'    # "Section name" (sentence case)
        ]

        # Common section indicators to help with detection
        self.section_indicators = {
            'target', 'prospects', 'personas', 'competitors', 'pricing', 'proof',
            'differentiators', 'capabilities', 'challenges', 'trends', 'scope',
            'deployment', 'model', 'powered', 'dependent', 'listen', 'questions',
            'ask', 'products', 'related', 'points', 'market', 'provider'
        }

        # Minimum content thresholds for page validation
        self.min_text_length = 200
        self.min_sections_required = 2  # Reduced since we're auto-detecting

        # Analysis cache
        self._section_analysis_cache = {}

        # Now set up the PDF reader (this will call _analyze_document_structure)
        self.setup_pdf_reader()

    def setup_pdf_reader(self) -> None:
        """Initialize the PDF reader and validate the PDF."""
        try:
            with open(self.pdf_path, 'rb') as file:
                self.pdf_reader = PyPDF2.PdfReader(file)
                page_count = len(self.pdf_reader.pages)
                print(f"Successfully loaded PDF: {self.pdf_path.name}")
                print(f"Total pages: {page_count}")
                print("Analyzing document structure...")
                self._analyze_document_structure()
        except Exception as e:
            raise Exception(f"Error loading PDF: {e}")

    def extract_text_from_page(self, page_num: int) -> str:
        """Extract text from a specific page with error handling."""
        try:
            with open(self.pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                if page_num >= len(pdf_reader.pages):
                    return ""
                page = pdf_reader.pages[page_num]
                return page.extract_text()
        except Exception as e:
            print(f"Error extracting text from page {page_num + 1}: {e}")
            return ""

    def clean_text(self, text: str) -> str:
        """Clean and normalize extracted text."""
        if not text:
            return ""

        # Remove extra whitespace and normalize line breaks
        text = re.sub(r'\s+', ' ', text.strip())
        text = re.sub(r'\n\s*\n', '\n', text)

        # Fix common OCR issues
        text = text.replace('\u00a0', ' ')  # Replace non-breaking spaces
        text = text.replace('\u2022', '•')  # Normalize bullet points

        return text.strip()

    def _analyze_document_structure(self) -> None:
        """Analyze the first few pages to detect common section patterns."""
        sample_pages = min(10, len(self.pdf_reader.pages))  # Analyze first 10 pages
        section_frequency = {}

        for page_num in range(sample_pages):
            text = self.extract_text_from_page(page_num)
            if text and len(text) > self.min_text_length:
                sections = self._detect_sections_in_text(text)
                for section in sections:
                    section_frequency[section] = section_frequency.get(section, 0) + 1

        # Consider sections that appear in at least 20% of sample pages as common
        threshold = max(1, sample_pages * 0.2)
        self.common_sections = {
            section for section, freq in section_frequency.items()
            if freq >= threshold
        }

        if self.common_sections:
            print(f"Detected common sections: {', '.join(sorted(self.common_sections))}")
        else:
            print("No common sections detected - will use dynamic detection per page")

    def _detect_sections_in_text(self, text: str) -> List[str]:
        """Detect section headers in text using multiple patterns."""
        if not text:
            return []

        cache_key = hash(text[:500])  # Cache based on first 500 chars
        if cache_key in self._section_analysis_cache:
            return self._section_analysis_cache[cache_key]

        sections = []
        lines = text.split('\n')

        for line in lines:
            line = line.strip()
            if not line or len(line) < 3 or len(line) > 50:
                continue

            # Skip obvious non-section lines
            if any(skip in line.lower() for skip in ['page ', 'figure ', 'table ', 'http', 'www']):
                continue

            # Try each pattern
            for pattern in self.section_header_patterns:
                match = re.match(pattern, line)
                if match:
                    potential_section = match.group(1).strip()

                    # Validate if this looks like a real section
                    if self._is_likely_section_header(potential_section):
                        sections.append(potential_section)
                        break

        # Remove duplicates while preserving order
        unique_sections = []
        seen = set()
        for section in sections:
            if section.lower() not in seen:
                unique_sections.append(section)
                seen.add(section.lower())

        self._section_analysis_cache[cache_key] = unique_sections
        return unique_sections

    def _is_likely_section_header(self, text: str) -> bool:
        """Determine if text is likely a section header."""
        if not text or len(text) < 3:
            return False

        # Convert to lowercase for analysis
        text_lower = text.lower()

        # Check if contains common section indicators
        words = text_lower.split()
        has_indicator = any(word in self.section_indicators for word in words)

        # Additional heuristics
        is_reasonable_length = 3 <= len(text) <= 40
        has_reasonable_word_count = 1 <= len(words) <= 6
        not_all_lowercase = not text.islower() or len(words) == 1

        # Common business/product section patterns
        business_patterns = [
            r'\b(target|market|product|service|business|customer)\b',
            r'\b(competitive?|pricing|cost|revenue|sales)\b',
            r'\b(deployment|implementation|solution|capability)\b',
            r'\b(challenge|trend|opportunity|risk)\b',
            r'\b(question|listen|proof|point)\b'
        ]

        matches_business_pattern = any(re.search(pattern, text_lower) for pattern in business_patterns)

        return (has_indicator or matches_business_pattern) and is_reasonable_length and has_reasonable_word_count and not_all_lowercase

    def is_product_page(self, text: str) -> bool:
        """
        Determine if a page contains product information based on content analysis.

        Uses multiple heuristics:
        1. Text length threshold
        2. Presence of detected sections
        3. Content structure patterns
        4. Dynamic section detection
        """
        if not text or len(text) < self.min_text_length:
            return False

        # Detect sections in this specific page
        page_sections = self._detect_sections_in_text(text)

        # Count sections that match common patterns or previously detected ones
        relevant_section_count = 0
        text_lower = text.lower()

        # Check detected sections against common sections
        if self.common_sections:
            for section in page_sections:
                if any(common.lower() in section.lower() or section.lower() in common.lower()
                      for common in self.common_sections):
                    relevant_section_count += 1

        # Fallback: check for general product page indicators
        product_indicators = [
            'target', 'prospect', 'persona', 'differentiator', 'competitive',
            'product', 'capability', 'competitor', 'pricing', 'proof',
            'challenge', 'trend', 'scope', 'deployment', 'question'
        ]

        indicator_count = sum(1 for indicator in product_indicators
                            if indicator in text_lower)

        # Check for structured content (bullets, sections, etc.)
        has_bullets = len(re.findall(self.bullet_pattern, text, re.MULTILINE)) >= 3
        has_structure = len(page_sections) >= self.min_sections_required

        # Page is likely a product page based on multiple criteria
        return (
            (relevant_section_count >= 2) or  # Has relevant sections
            (has_structure and indicator_count >= 3) or  # Has structure + indicators
            (has_bullets and indicator_count >= 2) or  # Has bullets + some indicators
            (len(page_sections) >= 4 and indicator_count >= 1)  # Many sections + some indicators
        )

    def extract_product_name_and_description(self, text: str) -> Tuple[str, str]:
        """Extract product name and description from the beginning of the page."""
        lines = [line.strip() for line in text.split('\n') if line.strip()]

        if not lines:
            return "", ""

        # Skip common headers that aren't product names
        skip_patterns = [
            r'^page\s+\d+', r'^business\s+office',
            r'^\d+$', r'^target\s+', r'^related\s+'
        ]

        product_name = ""
        product_description = ""
        desc_lines = []

        for i, line in enumerate(lines[:15]):  # Check first 15 lines
            # Skip lines matching skip patterns
            if any(re.match(pattern, line.lower()) for pattern in skip_patterns):
                continue

            # First substantial line is likely the product name
            if not product_name and len(line) > 10:
                product_name = line

                # Collect next few lines as description
                for j in range(i + 1, min(i + 5, len(lines))):
                    next_line = lines[j]

                    # Stop if we hit a section header
                    if any(section.lower() in next_line.lower()
                          for section in self.expected_sections):
                        break

                    # Stop if line looks like a header (short, capitalized)
                    if len(next_line.split()) <= 3 and next_line.isupper():
                        break

                    desc_lines.append(next_line)

                product_description = ' '.join(desc_lines)
                break

        return product_name, product_description

    def extract_previous_name(self, text: str) -> str:
        """Extract previous name for reference if it exists."""
        patterns = [
            r'Previous name for reference[:\s]*(.+?)(?:\n|$)',
            r'Formerly known as[:\s]*(.+?)(?:\n|$)',
            r'Previously[:\s]*(.+?)(?:\n|$)'
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()

        return ""

    def extract_section_content(self, text: str, section_name: str) -> str:
        """Extract content for a specific section using dynamic section detection."""
        if not text or not section_name:
            return ""

        # Get all detected sections for this text
        all_sections = self._detect_sections_in_text(text)

        # Find the best matching section (exact match or fuzzy match)
        target_section = None
        section_name_lower = section_name.lower()

        # Try exact match first
        for section in all_sections:
            if section.lower() == section_name_lower:
                target_section = section
                break

        # Try fuzzy matching if no exact match
        if not target_section:
            for section in all_sections:
                if (section_name_lower in section.lower() or
                    section.lower() in section_name_lower or
                    any(word in section.lower() for word in section_name_lower.split())):
                    target_section = section
                    break

        if not target_section:
            return ""

        # Create pattern to find the section content
        escaped_section = re.escape(target_section)

        # Build stop pattern using all detected sections
        stop_sections = [s for s in all_sections if s != target_section]
        if stop_sections:
            stop_pattern = '|'.join(re.escape(s) for s in stop_sections)
            pattern = rf'{escaped_section}\s*:?\s*(.*?)(?=(?:{stop_pattern})|$)'
        else:
            pattern = rf'{escaped_section}\s*:?\s*(.*?)$'

        match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        if match:
            content = match.group(1).strip()

            # Clean up the content
            lines = content.split('\n')
            cleaned_lines = []

            for line in lines:
                line = line.strip()
                if not line:
                    continue

                # Stop if we hit another section header
                if any(line.lower().startswith(section.lower()) for section in all_sections if section != target_section):
                    break

                cleaned_lines.append(line)

            return '\n'.join(cleaned_lines).strip()

        return ""

    def extract_bullet_points(self, text: str) -> List[str]:
        """Extract bullet points from text."""
        if not text:
            return []

        bullet_points = []
        lines = text.split('\n')

        for line in lines:
            line = line.strip()
            match = re.match(self.bullet_pattern, line)
            if match:
                bullet_points.append(match.group(1).strip())
            elif line and not bullet_points:
                # If no bullets found, treat each non-empty line as a point
                if len(line) > 10:  # Avoid very short lines
                    bullet_points.append(line)

        return bullet_points

    def extract_target_info(self, text: str) -> Dict[str, Union[str, List[str], Dict[str, List[str]]]]:
        """Extract target prospects and personas information."""
        target_info = {
            "target_prospects": {"description": "", "bullet_points": []},
            "target_personas": {"decision_makers": [], "influencers": []},
        }

        # Extract target prospects
        prospects_content = self.extract_section_content(text, "Target prospects")
        if prospects_content:
            target_info["target_prospects"]["description"] = prospects_content
            target_info["target_prospects"]["bullet_points"] = self.extract_bullet_points(prospects_content)

        # Extract target personas
        personas_content = self.extract_section_content(text, "Target personas")
        if personas_content:
            # Look for decision makers
            dm_match = re.search(r'Decision makers?[:\s]*(.+?)(?=Influencers|$)',
                               personas_content, re.IGNORECASE | re.DOTALL)
            if dm_match:
                dm_text = dm_match.group(1).strip()
                target_info["target_personas"]["decision_makers"] = [
                    item.strip() for item in re.split(r'[,;]|\n', dm_text)
                    if item.strip()
                ]

            # Look for influencers
            inf_match = re.search(r'Influencers?[:\s]*(.+?)$',
                                personas_content, re.IGNORECASE | re.DOTALL)
            if inf_match:
                inf_text = inf_match.group(1).strip()
                target_info["target_personas"]["influencers"] = [
                    item.strip() for item in re.split(r'[,;]|\n', inf_text)
                    if item.strip()
                ]

        return target_info

    def extract_boolean_field(self, text: str, field_name: str) -> Optional[bool]:
        """Extract boolean fields like 'AI Powered' or 'EMR Dependent'."""
        pattern = rf'{re.escape(field_name)}\s*[:\s]*([YyNn]\w*|[Tt]rue|[Ff]alse|Yes|No)'
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            value = match.group(1).lower()
            return value.startswith(('y', 't'))

        return None

    def parse_page(self, page_num: int) -> Optional[ProductInfo]:
        """Parse a single page and return structured ProductInfo object."""
        raw_text = self.extract_text_from_page(page_num)

        if not raw_text:
            print(f"Page {page_num + 1}: No text extracted")
            return None

        clean_text = self.clean_text(raw_text)

        if not self.is_product_page(clean_text):
            print(f"Page {page_num + 1}: Skipped (not a product page)")
            return None

        print(f"Page {page_num + 1}: Processing product page...")

        # Extract basic product information
        product_name, product_description = self.extract_product_name_and_description(clean_text)
        previous_name = self.extract_previous_name(clean_text)

        # Extract target information
        target_info = self.extract_target_info(clean_text)

        # Get all sections detected in this page
        page_sections = self._detect_sections_in_text(clean_text)
        print(f"Page {page_num + 1}: Detected sections: {', '.join(page_sections)}")

        # Extract content using flexible section matching
        differentiators = self.extract_bullet_points(
            self.extract_section_content(clean_text, "Differentiators")
        )

        product_capabilities = self.extract_bullet_points(
            self.extract_section_content(clean_text, "Product Capabilities") or
            self.extract_section_content(clean_text, "Capabilities")
        )

        market_trends = self.extract_bullet_points(
            self.extract_section_content(clean_text, "Market trends") or
            self.extract_section_content(clean_text, "Market Trends") or
            self.extract_section_content(clean_text, "Trends")
        )

        provider_challenges = self.extract_bullet_points(
            self.extract_section_content(clean_text, "Provider challenges") or
            self.extract_section_content(clean_text, "Challenges")
        )

        what_to_listen_for = self.extract_bullet_points(
            self.extract_section_content(clean_text, "What to listen for") or
            self.extract_section_content(clean_text, "Listen for")
        )

        questions_to_ask = self.extract_bullet_points(
            self.extract_section_content(clean_text, "Questions to ask") or
            self.extract_section_content(clean_text, "Questions")
        )

        related_products = self.extract_bullet_points(
            self.extract_section_content(clean_text, "Related Products") or
            self.extract_section_content(clean_text, "Related")
        )

        competitors = self.extract_bullet_points(
            self.extract_section_content(clean_text, "Competitors")
        )

        # Extract pricing information
        pricing_content = (
            self.extract_section_content(clean_text, "Pricing") or
            self.extract_section_content(clean_text, "Price") or
            self.extract_section_content(clean_text, "Cost")
        )
        pricing = {
            "content": pricing_content,
            "bullet_points": self.extract_bullet_points(pricing_content)
        }

        # Extract proof points
        proof_content = (
            self.extract_section_content(clean_text, "Proof points") or
            self.extract_section_content(clean_text, "Proof Points") or
            self.extract_section_content(clean_text, "Proof")
        )
        proof_points = {
            "content": proof_content,
            "bullet_points": self.extract_bullet_points(proof_content)
        }

        # Extract simple text fields with flexible matching
        service_scope = (
            self.extract_section_content(clean_text, "Service Scope") or
            self.extract_section_content(clean_text, "Scope")
        )
        deployment_model = (
            self.extract_section_content(clean_text, "Deployment Model") or
            self.extract_section_content(clean_text, "Deployment") or
            self.extract_section_content(clean_text, "Model")
        )

        # Extract boolean fields
        ai_powered = self.extract_boolean_field(clean_text, "AI Powered")
        emr_dependent = self.extract_boolean_field(clean_text, "EMR Dependent")

        # Market facing content (if present)
        market_facing_content = {
            "acute_rcm_services": "",
            "shortcuts_page": "",
            "reimbursement_web_content": ""
        }

        return ProductInfo(
            page_number=page_num + 1,
            product_name=product_name,
            product_description=product_description,
            previous_name=previous_name,
            differentiators=differentiators,
            product_capabilities=product_capabilities,
            market_trends=market_trends,
            provider_challenges=provider_challenges,
            what_to_listen_for=what_to_listen_for,
            questions_to_ask=questions_to_ask,
            target_prospects=target_info["target_prospects"],
            target_personas=target_info["target_personas"],
            related_products=related_products,
            competitors=competitors,
            proof_points=proof_points,
            pricing=pricing,
            service_scope=service_scope,
            deployment_model=deployment_model,
            ai_powered=ai_powered,
            emr_dependent=emr_dependent,
            market_facing_content=market_facing_content,
            raw_text=raw_text
        )

    def parse_range(self, start_page: int = 0, end_page: Optional[int] = None) -> List[ProductInfo]:
        """Parse a range of pages and return list of ProductInfo objects."""
        if not self.pdf_reader:
            raise Exception("PDF reader not initialized")

        total_pages = len(self.pdf_reader.pages)

        if end_page is None:
            end_page = total_pages
        else:
            end_page = min(end_page, total_pages)

        print(f"Parsing pages {start_page + 1} to {end_page}...")

        products = []
        skipped_pages = 0

        for page_num in range(start_page, end_page):
            try:
                product_info = self.parse_page(page_num)
                if product_info:
                    products.append(product_info)
                    # Update detected sections from this page
                    page_text = self.extract_text_from_page(page_num)
                    if page_text:
                        page_sections = self._detect_sections_in_text(page_text)
                        self.detected_sections.update(page_sections)
                else:
                    skipped_pages += 1
            except Exception as e:
                print(f"Error processing page {page_num + 1}: {e}")
                skipped_pages += 1

        print(f"\nParsing complete!")
        print(f"Products found: {len(products)}")
        print(f"Pages skipped: {skipped_pages}")

        return products

    def parse_all(self) -> List[ProductInfo]:
        """Parse all pages in the PDF."""
        return self.parse_range()

    def save_to_json(self, products: List[ProductInfo], output_path: str) -> None:
        """Save parsed product data to JSON file."""
        # Convert ProductInfo objects to dictionaries
        products_data = []
        for product in products:
            product_dict = {
                "page_number": product.page_number,
                "product_name": product.product_name,
                "product_description": product.product_description,
                "previous_name": product.previous_name,
                "differentiators": product.differentiators,
                "product_capabilities": product.product_capabilities,
                "market_trends": product.market_trends,
                "provider_challenges": product.provider_challenges,
                "what_to_listen_for": product.what_to_listen_for,
                "questions_to_ask": product.questions_to_ask,
                "target_prospects": product.target_prospects,
                "target_personas": product.target_personas,
                "related_products": product.related_products,
                "competitors": product.competitors,
                "proof_points": product.proof_points,
                "pricing": product.pricing,
                "service_scope": product.service_scope,
                "deployment_model": product.deployment_model,
                "ai_powered": product.ai_powered,
                "emr_dependent": product.emr_dependent,
                "market_facing_content": product.market_facing_content,
                "raw_text": product.raw_text if hasattr(product, 'include_raw_text') else None
            }
            products_data.append(product_dict)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(products_data, f, indent=2, ensure_ascii=False)

        print(f"Data saved to {output_path}")

    def get_summary(self, products: List[ProductInfo]) -> Dict[str, Union[int, List[str]]]:
        """Generate a summary of parsed products."""
        if not products:
            return {
                "total_products": 0,
                "product_names": [],
                "detected_sections": list(self.detected_sections),
                "common_sections": list(self.common_sections)
            }

        return {
            "total_products": len(products),
            "product_names": [p.product_name for p in products if p.product_name],
            "pages_with_products": [p.page_number for p in products],
            "unique_competitors": list(set([
                comp for p in products for comp in p.competitors
            ])),
            "products_with_ai": len([p for p in products if p.ai_powered]),
            "products_with_emr_dependency": len([p for p in products if p.emr_dependent]),
            "detected_sections": list(self.detected_sections),
            "common_sections": list(self.common_sections)
        }


def main():
    """Command line interface for the PDF parser."""
    parser = argparse.ArgumentParser(description='Parse PDF for product information')
    parser.add_argument('pdf_path', help='Path to the PDF file')
    parser.add_argument('--output', '-o', default='products.json',
                       help='Output JSON file path')
    parser.add_argument('--start', '-s', type=int, default=0,
                       help='Start page (0-indexed)')
    parser.add_argument('--end', '-e', type=int,
                       help='End page (0-indexed, exclusive)')
    parser.add_argument('--summary', action='store_true',
                       help='Print summary after parsing')

    args = parser.parse_args()

    try:
        # Initialize parser
        pdf_parser = ProductPDFParser(args.pdf_path)

        # Parse pages
        products = pdf_parser.parse_range(args.start, args.end)

        if not products:
            print("No product pages found in the specified range.")
            return

        # Save results
        pdf_parser.save_to_json(products, args.output)

        # Print summary if requested
        if args.summary:
            summary = pdf_parser.get_summary(products)
            print("\n" + "="*50)
            print("PARSING SUMMARY")
            print("="*50)
            print(f"Total products found: {summary['total_products']}")
            print(f"Pages with products: {', '.join(map(str, summary['pages_with_products']))}")
            print(f"Products with AI: {summary['products_with_ai']}")
            print(f"Products with EMR dependency: {summary['products_with_emr_dependency']}")

            if summary['product_names']:
                print(f"\nProduct names:")
                for name in summary['product_names']:
                    print(f"  - {name}")

            if summary['unique_competitors']:
                print(f"\nUnique competitors mentioned:")
                for comp in summary['unique_competitors'][:10]:  # Show first 10
                    print(f"  - {comp}")

    except Exception as e:
        print(f"Error: {e}")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())