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

        # Remove common PDF artifacts
        text = re.sub(r'©\s*\d{4}.*?All rights reserved\.?', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\d+\s*(?:Business Office Performance Services|[A-Z][a-z]+\s+[A-Z][a-z]+)', ' ', text)

        # Fix common OCR issues
        text = text.replace('\u00a0', ' ')  # Replace non-breaking spaces
        text = text.replace('\u2022', '•')  # Normalize bullet points
        text = text.replace('AI-generated content may be incorrect.', '')

        # Add line breaks before section headers for better parsing
        # Look for section headers that are merged with other text and separate them
        section_patterns = [
            (r'(\w)(Previous name for reference:)', r'\1\n\2'),
            (r'(\w)(Differentiators)', r'\1\n\2'),
            (r'(\w)(Product Capabilities)', r'\1\n\2'),
            (r'(\w)(Market trends:?)', r'\1\n\2'),
            (r'(\w)(Provider Challenges)', r'\1\n\2'),
            (r'(\.)?(Target prospects)', r'\1\n\2'),
            (r'(\w)(Target personas)', r'\1\n\2'),
            (r'(\w)(Related Products)', r'\1\n\2'),
            (r'(\w)(Competitors)', r'\1\n\2'),
            (r'(\w)(Proof points)', r'\1\n\2'),
            (r'(\w)(Pricing)', r'\1\n\2'),
            (r'(\w)(Service Scope)', r'\1\n\2'),
            (r'(\w)(Deployment Model)', r'\1\n\2'),
            (r'(\w)(AI Powered\??)', r'\1\n\2'),
            (r'(\w)(EMR Dependent\??)', r'\1\n\2'),
            (r'(\w)(Market facing content)', r'\1\n\2'),
            (r'(\w)(What to listen for)', r'\1\n\2'),
            (r'(\w)(Questions to ask)', r'\1\n\2')
        ]

        for pattern, replacement in section_patterns:
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

        # Clean up multiple spaces and normalize
        text = re.sub(r'\s+', ' ', text.strip())
        text = re.sub(r'\s*\n\s*', '\n', text)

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

        # Define known section patterns that appear in the actual PDF
        known_sections = [
            'Previous name for reference',
            'Differentiators',
            'Product Capabilities',
            'Market trends',
            'Provider Challenges',
            'Target prospects',
            'Target personas',
            'Related Products',
            'Competitors',
            'Proof points',
            'Pricing',
            'Service Scope',
            'Deployment Model',
            'AI Powered',
            'EMR Dependent',
            'Market facing content',
            'What to listen for',
            'Questions to ask'
        ]

        # Look for these sections in the text (case insensitive)
        for section in known_sections:
            # Try different variations
            patterns_to_try = [
                re.escape(section) + r'\??:?',
                re.escape(section) + r'\s*\??:?',
                re.escape(section).replace(' ', r'\s+'),
            ]

            for pattern in patterns_to_try:
                if re.search(pattern, text, re.IGNORECASE):
                    sections.append(section)
                    break

        # Also try the original line-by-line approach for any we missed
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
        if not text:
            return "", ""

        # Look for the actual product name pattern in the messy text
        # The product name usually appears early and is followed by description

        # First try to find "Business Office Performance Services" or similar patterns
        product_name_patterns = [
            r'([A-Z][A-Za-z\s]{10,50}(?:Services?|Solutions?|Platform|System|Management))',
            r'Business Office Performance Services',
            r'([A-Z][A-Za-z\s]{5,30}(?:Performance|Management|Solutions?))',
        ]

        product_name = ""
        for pattern in product_name_patterns:
            match = re.search(pattern, text)
            if match:
                potential_name = match.group(1) if match.groups() else match.group(0)
                # Clean up the name
                potential_name = potential_name.strip()
                if len(potential_name) > 5 and not any(skip in potential_name.lower()
                                                      for skip in ['target', 'previous', 'differentiator']):
                    product_name = potential_name
                    break

        # If no specific pattern found, try to extract from the beginning
        if not product_name:
            # Look for substantial text before "Previous name" or "Differentiators"
            match = re.search(r'^(.*?)(?:Previous name|Differentiators)', text, re.IGNORECASE)
            if match:
                potential_text = match.group(1).strip()
                # Extract the longest meaningful phrase
                sentences = re.split(r'[.!?]', potential_text)
                for sentence in sentences:
                    sentence = sentence.strip()
                    if len(sentence) > 10 and len(sentence) < 100:
                        product_name = sentence
                        break

        # Extract description - look for text that describes the solution
        description_patterns = [
            r'A\s+customizable.*?(?=Previous name|Differentiators|$)',
            r'((?:A|An)\s+[a-z].*?solution.*?)(?=Previous name|Differentiators|Target|$)',
            r'(.*?management.*?solution.*?)(?=Previous name|Differentiators|$)'
        ]

        product_description = ""
        for pattern in description_patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                desc = match.group(1) if match.groups() else match.group(0)
                desc = desc.strip()
                if len(desc) > 20:
                    product_description = desc
                    break

        # Clean up the extracted values
        if product_name:
            product_name = re.sub(r'\s+', ' ', product_name).strip()
        if product_description:
            product_description = re.sub(r'\s+', ' ', product_description).strip()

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
        """Extract content for a specific section using improved pattern matching."""
        if not text or not section_name:
            return ""

        # Normalize section name for matching
        section_name_clean = section_name.strip().rstrip(':')

        # Create flexible patterns to find the section
        patterns_to_try = [
            # Exact match with optional colon and content until next section
            rf'{re.escape(section_name_clean)}\s*:?\s*(.*?)(?=(?:Previous name|Differentiators|Product Capabilities|Market trends|Provider Challenges|Target prospects|Target personas|Related Products|Competitors|Proof points|Pricing|Service Scope|Deployment Model|AI Powered|EMR Dependent|Market facing content|What to listen for|Questions to ask))',
            # More flexible word-boundary matching
            rf'\b{re.escape(section_name_clean)}\b\s*:?\s*(.*?)(?=(?:Previous name|Differentiators|Product Capabilities|Market trends|Provider Challenges|Target prospects|Target personas|Related Products|Competitors|Proof points|Pricing|Service Scope|Deployment Model|AI Powered|EMR Dependent|Market facing content|What to listen for|Questions to ask))',
            # Try with spaces as flexible whitespace
            rf'{re.escape(section_name_clean).replace(" ", "\\s+")}\s*:?\s*(.*?)(?=(?:Previous name|Differentiators|Product Capabilities|Market trends|Provider Challenges|Target prospects|Target personas|Related Products|Competitors|Proof points|Pricing|Service Scope|Deployment Model|AI Powered|EMR Dependent|Market facing content|What to listen for|Questions to ask))'
        ]

        content = ""
        for pattern in patterns_to_try:
            match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
            if match:
                content = match.group(1).strip()
                break

        # If still no match, try a simpler approach
        if not content:
            # Look for the section name anywhere and grab text after it
            simple_pattern = rf'{re.escape(section_name_clean)}\s*:?\s*([^\n]*(?:\n[^\n]*)*?)(?=\n\s*[A-Z]|$)'
            match = re.search(simple_pattern, text, re.IGNORECASE)
            if match:
                content = match.group(1).strip()

        # Clean up the extracted content
        if content:
            # Remove any section headers that got captured
            content = re.sub(r'^(Previous name|Differentiators|Product Capabilities|Market trends|Provider Challenges|Target prospects|Target personas|Related Products|Competitors|Proof points|Pricing|Service Scope|Deployment Model|AI Powered|EMR Dependent|Market facing content|What to listen for|Questions to ask)\s*:?\s*', '', content, flags=re.IGNORECASE | re.MULTILINE)

            # Clean up extra whitespace
            content = re.sub(r'\s+', ' ', content).strip()

        return content

    def extract_bullet_points(self, text: str) -> List[str]:
        """Extract bullet points from text with improved parsing."""
        if not text:
            return []

        bullet_points = []

        # First try to find explicit bullet points
        bullet_matches = re.findall(r'•\s*([^•]+)', text)
        if bullet_matches:
            bullet_points = [point.strip() for point in bullet_matches if point.strip()]

        # If no bullets found, try other patterns
        if not bullet_points:
            # Try finding content separated by multiple spaces or line breaks
            # This handles the case where bullets got lost in PDF extraction
            lines = re.split(r'\s{3,}|\n+', text)
            for line in lines:
                line = line.strip()
                if len(line) > 5 and len(line) < 200:  # Reasonable bullet point length
                    # Skip section headers
                    if not any(header in line for header in ['Differentiators', 'Capabilities', 'challenges', 'trends', 'prospects', 'personas', 'Products', 'Competitors', 'points', 'Pricing', 'Scope', 'Model', 'Powered', 'Dependent']):
                        bullet_points.append(line)

        # Clean up the bullet points
        cleaned_points = []
        for point in bullet_points:
            # Remove any remaining bullet characters
            point = re.sub(r'^[•·▪▫-]\s*', '', point)
            point = point.strip()
            if len(point) > 3:  # Keep only substantial content
                cleaned_points.append(point)

        return cleaned_points[:10]  # Limit to reasonable number

    def extract_target_info(self, text: str) -> Dict[str, Union[str, List[str], Dict[str, List[str]]]]:
        """Extract target prospects and personas information with improved parsing."""
        target_info = {
            "target_prospects": {"description": "", "bullet_points": []},
            "target_personas": {"decision_makers": [], "influencers": []},
        }

        # Extract target prospects
        prospects_content = self.extract_section_content(text, "Target prospects")
        if prospects_content:
            target_info["target_prospects"]["description"] = prospects_content
            # Parse bullet points from prospects
            prospects_points = self.extract_bullet_points(prospects_content)
            # Also try to split by common patterns
            if not prospects_points:
                # Split by patterns that indicate separate items
                parts = re.split(r'\s+(?=\$\d+|[A-Z].*(?:revenue|system|hospital|provider))', prospects_content)
                prospects_points = [part.strip() for part in parts if len(part.strip()) > 5]
            target_info["target_prospects"]["bullet_points"] = prospects_points

        # Extract target personas with more flexible parsing
        personas_content = self.extract_section_content(text, "Target personas")
        if personas_content:
            # Look for decision makers with more flexible patterns
            dm_patterns = [
                r'Decision makers?[:\s]*(.+?)(?=Influencers|$)',
                r'•\s*Decision makers?[:\s]*(.+?)(?=•\s*Influencers|$)'
            ]

            for pattern in dm_patterns:
                dm_match = re.search(pattern, personas_content, re.IGNORECASE | re.DOTALL)
                if dm_match:
                    dm_text = dm_match.group(1).strip()
                    # Split by various delimiters
                    dm_items = re.split(r'[,;]|\s*•\s*', dm_text)
                    target_info["target_personas"]["decision_makers"] = [
                        item.strip() for item in dm_items if item.strip() and len(item.strip()) > 2
                    ]
                    break

            # Look for influencers
            inf_patterns = [
                r'Influencers?[:\s]*(.+?)$',
                r'•\s*Influencers?[:\s]*(.+?)$'
            ]

            for pattern in inf_patterns:
                inf_match = re.search(pattern, personas_content, re.IGNORECASE | re.DOTALL)
                if inf_match:
                    inf_text = inf_match.group(1).strip()
                    # Split by various delimiters
                    inf_items = re.split(r'[,;]|\s*•\s*', inf_text)
                    target_info["target_personas"]["influencers"] = [
                        item.strip() for item in inf_items if item.strip() and len(item.strip()) > 2
                    ]
                    break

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