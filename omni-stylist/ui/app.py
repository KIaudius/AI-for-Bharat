"""
Omni-Stylist Streamlit Web Interface — Premium Edition.

Run with:
    streamlit run ui/app.py
"""
from __future__ import annotations

import base64
import os
import sys
from typing import Any, Dict, List, Optional

import httpx
import streamlit as st
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
REQUEST_TIMEOUT = 30.0

# ── Page config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Omni-Stylist | AI Shopping Concierge",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Premium Custom CSS ───────────────────────────────────────────────────────

st.markdown(
    """
    <style>
    /* ── Import Google Fonts ────────────────────────────────────── */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=Outfit:wght@400;500;600;700;800&display=swap');

    /* ── Global Overrides ───────────────────────────────────────── */
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    .stApp {
        background: linear-gradient(160deg, #0F0F1A 0%, #16132B 40%, #0F0F1A 100%);
    }

    /* ── Hero Banner ────────────────────────────────────────────── */
    .hero-banner {
        background: linear-gradient(135deg, #1A1A2E 0%, #2D1B69 50%, #1A1A2E 100%);
        border-radius: 20px;
        padding: 2.5rem 3rem;
        margin-bottom: 2rem;
        border: 1px solid rgba(167, 139, 250, 0.2);
        position: relative;
        overflow: hidden;
    }
    .hero-banner::before {
        content: '';
        position: absolute;
        top: -50%;
        left: -50%;
        width: 200%;
        height: 200%;
        background: radial-gradient(circle at 30% 50%,
            rgba(167, 139, 250, 0.08) 0%,
            transparent 50%);
        animation: heroGlow 8s ease-in-out infinite alternate;
    }
    @keyframes heroGlow {
        0% { transform: translate(0, 0) scale(1); }
        100% { transform: translate(5%, -5%) scale(1.1); }
    }
    .hero-title {
        font-family: 'Outfit', sans-serif;
        font-size: 2.8rem;
        font-weight: 800;
        background: linear-gradient(135deg, #E8E8F0 0%, #A78BFA 50%, #7C3AED 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        margin-bottom: 0.5rem;
        position: relative;
        z-index: 1;
    }
    .hero-subtitle {
        font-size: 1.1rem;
        color: #9CA3AF;
        font-weight: 400;
        position: relative;
        z-index: 1;
    }

    /* ── Tech Badges ────────────────────────────────────────────── */
    .tech-badges {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        margin-top: 1rem;
        position: relative;
        z-index: 1;
    }
    .tech-badge {
        background: linear-gradient(135deg, rgba(167, 139, 250, 0.2), rgba(124, 58, 237, 0.1));
        color: #C4B5FD;
        padding: 5px 14px;
        border-radius: 20px;
        font-size: 0.75rem;
        font-weight: 600;
        letter-spacing: 0.5px;
        border: 1px solid rgba(167, 139, 250, 0.25);
        backdrop-filter: blur(10px);
    }

    /* ── Glassmorphism Cards ─────────────────────────────────────── */
    .product-card {
        background: rgba(26, 26, 46, 0.6);
        backdrop-filter: blur(20px);
        border: 1px solid rgba(167, 139, 250, 0.15);
        border-radius: 16px;
        padding: 1.5rem;
        margin: 1rem 0;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        position: relative;
    }
    .product-card:hover {
        border-color: rgba(167, 139, 250, 0.4);
        box-shadow: 0 8px 32px rgba(167, 139, 250, 0.12),
                    0 0 0 1px rgba(167, 139, 250, 0.1);
        transform: translateY(-2px);
    }

    /* ── Product Name ───────────────────────────────────────────── */
    .product-name {
        font-family: 'Outfit', sans-serif;
        font-size: 1.4rem;
        font-weight: 700;
        color: #F3F0FF;
        margin-bottom: 0.3rem;
    }
    .brand-name {
        font-size: 0.85rem;
        color: #A78BFA;
        font-weight: 600;
        letter-spacing: 0.5px;
        text-transform: uppercase;
        margin-bottom: 0.8rem;
    }

    /* ── Price Tag ───────────────────────────────────────────────── */
    .price-tag {
        font-family: 'Outfit', sans-serif;
        font-size: 1.6rem;
        font-weight: 700;
        background: linear-gradient(135deg, #F59E0B, #FBBF24);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }

    /* ── Stock Badges ───────────────────────────────────────────── */
    .stock-ok {
        background: rgba(16, 185, 129, 0.15);
        color: #34D399;
        padding: 4px 14px;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 600;
        border: 1px solid rgba(16, 185, 129, 0.3);
        display: inline-block;
    }
    .stock-low {
        background: rgba(244, 114, 182, 0.15);
        color: #F472B6;
        padding: 4px 14px;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 600;
        border: 1px solid rgba(244, 114, 182, 0.3);
        display: inline-block;
    }
    .stock-out {
        background: rgba(239, 68, 68, 0.15);
        color: #F87171;
        padding: 4px 14px;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 600;
        border: 1px solid rgba(239, 68, 68, 0.3);
        display: inline-block;
    }

    /* ── Match Score ─────────────────────────────────────────────── */
    .match-score {
        color: #818CF8;
        font-size: 0.85rem;
        font-weight: 500;
        display: inline-block;
    }

    /* ── Tag Pills ──────────────────────────────────────────────── */
    .tag-row {
        display: flex;
        gap: 6px;
        flex-wrap: wrap;
        margin: 6px 0;
    }
    .tag-pill {
        background: rgba(99, 102, 241, 0.12);
        color: #A5B4FC;
        padding: 3px 10px;
        border-radius: 12px;
        font-size: 0.72rem;
        font-weight: 500;
        border: 1px solid rgba(99, 102, 241, 0.15);
    }
    .material-pill {
        background: rgba(245, 158, 11, 0.1);
        color: #FCD34D;
        padding: 3px 10px;
        border-radius: 12px;
        font-size: 0.72rem;
        font-weight: 500;
        border: 1px solid rgba(245, 158, 11, 0.15);
    }
    .occasion-pill {
        background: rgba(16, 185, 129, 0.1);
        color: #6EE7B7;
        padding: 3px 10px;
        border-radius: 12px;
        font-size: 0.72rem;
        font-weight: 500;
        border: 1px solid rgba(16, 185, 129, 0.15);
    }

    /* ── Color Swatches ─────────────────────────────────────────── */
    .color-swatch-row {
        display: flex;
        gap: 6px;
        align-items: center;
        margin: 6px 0;
    }
    .color-swatch {
        width: 18px;
        height: 18px;
        border-radius: 50%;
        border: 2px solid rgba(255, 255, 255, 0.2);
        display: inline-block;
    }
    .color-label {
        font-size: 0.75rem;
        color: #9CA3AF;
        margin-left: 2px;
    }

    /* ── Season Badge ───────────────────────────────────────────── */
    .season-badge {
        background: rgba(139, 92, 246, 0.1);
        color: #C4B5FD;
        padding: 3px 12px;
        border-radius: 12px;
        font-size: 0.72rem;
        font-weight: 600;
        border: 1px solid rgba(139, 92, 246, 0.2);
        display: inline-block;
    }

    /* ── Search Section ─────────────────────────────────────────── */
    .search-header {
        font-family: 'Outfit', sans-serif;
        font-size: 1.5rem;
        font-weight: 700;
        color: #E8E8F0;
        margin-bottom: 0.5rem;
    }
    .search-hint {
        color: #6B7280;
        font-size: 0.85rem;
    }

    /* ── Results Stats Bar ──────────────────────────────────────── */
    .results-stats {
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.1), rgba(99, 102, 241, 0.1));
        border: 1px solid rgba(16, 185, 129, 0.2);
        border-radius: 12px;
        padding: 1rem 1.5rem;
        margin: 1rem 0;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
    }
    .stat-item {
        font-size: 0.9rem;
        color: #D1D5DB;
    }
    .stat-value {
        font-weight: 700;
        color: #34D399;
    }

    /* ── Scenario Buttons ───────────────────────────────────────── */
    .scenario-card {
        background: linear-gradient(135deg, rgba(26, 26, 46, 0.8), rgba(45, 27, 105, 0.3));
        border: 1px solid rgba(167, 139, 250, 0.15);
        border-radius: 12px;
        padding: 1rem;
        text-align: center;
        transition: all 0.3s ease;
    }
    .scenario-card:hover {
        border-color: rgba(167, 139, 250, 0.4);
        box-shadow: 0 4px 20px rgba(167, 139, 250, 0.1);
    }

    /* ── Sidebar Styling ────────────────────────────────────────── */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #12112A 0%, #1A1A2E 100%) !important;
        border-right: 1px solid rgba(167, 139, 250, 0.1) !important;
    }
    .sidebar-header {
        font-family: 'Outfit', sans-serif;
        font-size: 1.2rem;
        font-weight: 700;
        color: #C4B5FD;
        margin-bottom: 0.2rem;
    }
    .sidebar-caption {
        color: #6B7280;
        font-size: 0.8rem;
    }
    .arch-card {
        background: linear-gradient(135deg, rgba(45, 27, 105, 0.3), rgba(26, 26, 46, 0.6));
        border: 1px solid rgba(167, 139, 250, 0.15);
        border-radius: 12px;
        padding: 1rem;
        margin-top: 0.5rem;
    }
    .arch-card ul {
        list-style: none;
        padding-left: 0;
        margin: 0;
    }
    .arch-card li {
        color: #9CA3AF;
        font-size: 0.82rem;
        padding: 3px 0;
    }
    .arch-card li::before {
        content: '◈ ';
        color: #A78BFA;
    }

    /* ── Expander Styling ───────────────────────────────────────── */
    .streamlit-expanderHeader {
        font-weight: 600;
        color: #C4B5FD !important;
    }

    /* ── Divider ────────────────────────────────────────────────── */
    .premium-divider {
        height: 1px;
        background: linear-gradient(90deg,
            transparent 0%,
            rgba(167, 139, 250, 0.3) 50%,
            transparent 100%);
        margin: 1.5rem 0;
        border: none;
    }

    /* ── Image Container ────────────────────────────────────────── */
    .product-image-container img {
        border-radius: 12px;
        border: 1px solid rgba(167, 139, 250, 0.1);
        transition: transform 0.3s ease, box-shadow 0.3s ease;
    }
    .product-image-container img:hover {
        transform: scale(1.03);
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.4);
    }

    /* ── Footer ─────────────────────────────────────────────────── */
    .footer {
        text-align: center;
        color: #4B5563;
        font-size: 0.75rem;
        padding: 2rem 0 1rem;
        border-top: 1px solid rgba(167, 139, 250, 0.08);
        margin-top: 3rem;
    }

    /* ── Button overrides ───────────────────────────────────────── */
    .stButton > button {
        border-radius: 10px !important;
        font-weight: 600 !important;
        transition: all 0.3s ease !important;
    }
    .stButton > button:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 16px rgba(167, 139, 250, 0.2) !important;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #7C3AED, #A78BFA) !important;
        border: none !important;
    }
    .stButton > button[kind="primary"]:hover {
        background: linear-gradient(135deg, #6D28D9, #8B5CF6) !important;
    }

    /* ── Uploaded image area ─────────────────────────────────────── */
    [data-testid="stFileUploader"] {
        border: 2px dashed rgba(167, 139, 250, 0.25) !important;
        border-radius: 12px !important;
        padding: 0.5rem !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Color name to CSS hex mapping ─────────────────────────────────────────────

COLOR_MAP: Dict[str, str] = {
    "red": "#EF4444", "blue": "#3B82F6", "green": "#22C55E",
    "black": "#1F2937", "white": "#F9FAFB", "brown": "#92400E",
    "gray": "#6B7280", "yellow": "#EAB308", "orange": "#F97316",
    "purple": "#A855F7", "pink": "#EC4899", "navy": "#1E3A5F",
    "beige": "#D2B48C", "teal": "#14B8A6", "coral": "#F87171",
    "gold": "#D4A017", "cream": "#FFFDD0", "silver": "#C0C0C0",
}

SEASON_ICONS: Dict[str, str] = {
    "summer": "☀️", "winter": "❄️", "spring": "🌸",
    "fall": "🍂", "all-season": "🔄",
}


# ── Helper functions ──────────────────────────────────────────────────────────

def _call_search_api(
    api_url: str,
    query: Optional[str],
    image_base64: Optional[str],
    category: Optional[str],
    budget_max: float,
    colors: List[str],
    in_stock_only: bool,
    limit: int = 5,
) -> Optional[Dict[str, Any]]:
    """POST /api/v1/search and return JSON response or None on error."""
    payload: Dict[str, Any] = {
        "text_query": query or None,
        "image_base64": image_base64,
        "filters": {
            "category": category,
            "max_price": budget_max,
            "colors": colors if colors else None,
            "in_stock_only": in_stock_only,
        },
        "limit": limit,
    }
    try:
        resp = httpx.post(
            f"{api_url}/api/v1/search",
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        st.error(
            f"Cannot connect to API at `{api_url}`. "
            "Start the backend: `uvicorn api.main:app --reload`"
        )
    except httpx.HTTPStatusError as exc:
        st.error(f"API {exc.response.status_code}: {exc.response.text[:300]}")
    except Exception as exc:
        st.error(f"Unexpected error: {exc}")
    return None


def _render_color_swatches(colors: List[str]) -> str:
    """Build HTML for small color dot swatches."""
    dots = ""
    for c in colors:
        hex_val = COLOR_MAP.get(c.lower(), "#6B7280")
        dots += f'<span class="color-swatch" style="background:{hex_val};" title="{c}"></span>'
    labels = ", ".join(c.capitalize() for c in colors)
    return f'<div class="color-swatch-row">{dots}<span class="color-label">{labels}</span></div>'


def _render_tag_pills(items: List[str], css_class: str = "tag-pill") -> str:
    """Build HTML for a row of pill-shaped tags."""
    pills = "".join(f'<span class="{css_class}">{t}</span>' for t in items)
    return f'<div class="tag-row">{pills}</div>'


def _display_product_card(product: Dict[str, Any], idx: int) -> None:
    """Render a single premium product recommendation card."""

    st.markdown('<div class="product-card">', unsafe_allow_html=True)

    img_col, info_col = st.columns([1, 2])

    with img_col:
        img_url = product.get("image_url", "")
        if img_url:
            try:
                st.markdown('<div class="product-image-container">', unsafe_allow_html=True)
                st.image(img_url, use_container_width=True)
                st.markdown('</div>', unsafe_allow_html=True)
            except Exception:
                st.markdown("🖼️ *Image unavailable*")

    with info_col:
        name = product.get("name", "Unknown Product")
        price = product.get("price", 0.0)
        currency = product.get("currency", "USD")
        stock = int(product.get("stock_count", 0))
        relevance = product.get("relevance_score", 0.0)
        brand = product.get("brand", "")
        colors = product.get("colors", [])
        materials = product.get("materials", [])
        occasions = product.get("occasions", [])
        season = product.get("season", "")
        style_tags = product.get("style_tags", [])

        # Brand + Name
        brand_html = f'<div class="brand-name">{brand}</div>' if brand else ""
        st.markdown(
            f'<div class="product-name">{name}</div>{brand_html}',
            unsafe_allow_html=True,
        )

        # Price + Stock + Match Score
        if stock > 5:
            stock_html = f'<span class="stock-ok">✓ {stock} in stock</span>'
        elif stock > 0:
            stock_html = f'<span class="stock-low">⚠ Only {stock} left</span>'
        else:
            stock_html = '<span class="stock-out">✗ Out of stock</span>'

        st.markdown(
            f'<span class="price-tag">{currency} {price:.2f}</span> &nbsp; '
            f'{stock_html} &nbsp; '
            f'<span class="match-score">✦ {relevance:.0%} match</span>',
            unsafe_allow_html=True,
        )

        # Colors
        if colors:
            st.markdown(_render_color_swatches(colors), unsafe_allow_html=True)

        # Season badge
        if season:
            icon = SEASON_ICONS.get(season, "")
            st.markdown(
                f'<span class="season-badge">{icon} {season.replace("-", " ").title()}</span>',
                unsafe_allow_html=True,
            )

        # Materials
        if materials:
            st.markdown(_render_tag_pills(materials, "material-pill"), unsafe_allow_html=True)

        # Occasions
        if occasions:
            st.markdown(_render_tag_pills(occasions, "occasion-pill"), unsafe_allow_html=True)

        # Style tags
        if style_tags:
            st.markdown(_render_tag_pills(style_tags, "tag-pill"), unsafe_allow_html=True)

        # Reasoning expander
        reasoning = product.get("reasoning", {})
        with st.expander("💡 Why recommended?"):
            for reason in reasoning.get("why_recommended", []):
                st.write(f"✓ {reason}")
            tradeoffs = reasoning.get("tradeoffs", [])
            if tradeoffs:
                st.write("**Tradeoffs:**")
                for t in tradeoffs:
                    st.write(f"⚠️ {t}")
            constraints = reasoning.get("constraint_satisfaction", {})
            if constraints:
                st.write("**Constraints satisfied:**")
                for k, v in constraints.items():
                    icon = "✅" if v else "❌"
                    st.write(f"{icon} {k.replace('_', ' ').title()}")

        # Action buttons
        c1, c2 = st.columns(2)
        pid = product.get("product_id", str(idx))
        with c1:
            if st.button("🔗  View Details", key=f"view_{pid}", use_container_width=True):
                st.info(f"Opening: {name}")
        with c2:
            if st.button(
                "🛒  Add to Cart",
                key=f"cart_{pid}",
                use_container_width=True,
                type="primary",
            ):
                st.success(f"Added **{name}** to cart!")

    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('<div class="premium-divider"></div>', unsafe_allow_html=True)


# ── Hero Banner ───────────────────────────────────────────────────────────────

st.markdown(
    """
    <div class="hero-banner">
        <div class="hero-title">✨ Omni-Stylist</div>
        <div class="hero-subtitle">
            Your AI-Powered Shopping Concierge — Discover, Explore & Shop Smarter
        </div>
        <div class="tech-badges">
            <span class="tech-badge">🧠 AWS Bedrock</span>
            <span class="tech-badge">🔍 OpenSearch</span>
            <span class="tech-badge">⚡ LangGraph Agent</span>
            <span class="tech-badge">🎯 CLIP Embeddings</span>
            <span class="tech-badge">📦 Real-Time Inventory</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        '<div class="sidebar-header">🎯 Search Filters</div>'
        '<div class="sidebar-caption">Set constraints — all results will satisfy these.</div>',
        unsafe_allow_html=True,
    )
    st.markdown("")

    sidebar_category = st.selectbox(
        "Category",
        ["All", "Dress", "Jacket", "Pants", "Shoes", "Accessories"],
    )

    sidebar_budget = st.slider(
        "Maximum Budget ($)",
        min_value=10,
        max_value=500,
        value=150,
        step=10,
    )

    sidebar_colors = st.multiselect(
        "Preferred Colors",
        ["Red", "Blue", "Green", "Black", "White", "Brown",
         "Gray", "Yellow", "Orange", "Purple", "Pink", "Navy",
         "Beige", "Teal", "Coral", "Gold"],
    )

    sidebar_in_stock = st.checkbox("In Stock Only", value=True)

    st.divider()
    sidebar_api_url = st.text_input("API Base URL", value=API_BASE_URL)

    st.markdown("---")
    st.markdown(
        """
        <div class="arch-card">
            <div style="font-weight:700;color:#C4B5FD;font-size:0.9rem;margin-bottom:6px;">
                ◇ Architecture Stack
            </div>
            <ul>
                <li>AWS Bedrock (Claude 3 Sonnet)</li>
                <li>Amazon OpenSearch k-NN</li>
                <li>S3 + CloudFront CDN</li>
                <li>Lambda + API Gateway</li>
                <li>LangGraph 6-node Workflow</li>
                <li>Redis Session Cache</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ── Search Section ────────────────────────────────────────────────────────────

st.markdown(
    '<div class="search-header">🔍 Discover Your Style</div>',
    unsafe_allow_html=True,
)

main_col, img_col = st.columns([2, 1])

with main_col:
    text_query = st.text_input(
        "Describe what you're looking for",
        placeholder="e.g. blue dress for summer wedding under $100",
        label_visibility="visible",
        key="text_query_input",
    )
    st.markdown(
        '<div class="search-hint">'
        '<strong>Try:</strong> '
        '"elegant floral midi dress for a wedding" · '
        '"lightweight puffer jacket for skiing" · '
        '"white leather sneakers platform"'
        '</div>',
        unsafe_allow_html=True,
    )

with img_col:
    uploaded_file = st.file_uploader(
        "Upload inspiration image (optional)",
        type=["jpg", "jpeg", "png", "webp"],
        key="image_upload",
    )
    if uploaded_file is not None:
        try:
            st.image(
                Image.open(uploaded_file),
                caption="Inspiration",
                use_container_width=True,
            )
        except Exception:
            st.warning("Cannot preview image.")

# ── Demo Scenarios ────────────────────────────────────────────────────────────

with st.expander("🎬 Quick Demo Scenarios", expanded=False):
    d1, d2, d3 = st.columns(3)
    scenario_query: Optional[str] = None
    with d1:
        if st.button("👗  Wedding Guest", use_container_width=True):
            scenario_query = "elegant floral midi dress for summer outdoor wedding"
    with d2:
        if st.button("🧥  Fall Office", use_container_width=True):
            scenario_query = "tailored blazer for professional work meetings"
    with d3:
        if st.button("🏃  Active Living", use_container_width=True):
            scenario_query = "breathable running shoes lightweight comfortable"

if scenario_query:
    text_query = scenario_query

# ── Search Button ─────────────────────────────────────────────────────────────

st.markdown("")
if st.button("✨  Search", type="primary", use_container_width=True):
    if not text_query and uploaded_file is None:
        st.error("Please enter a text query or upload an inspiration image.")
    else:
        image_b64: Optional[str] = None
        if uploaded_file is not None:
            uploaded_file.seek(0)
            image_b64 = base64.b64encode(uploaded_file.read()).decode()

        category_filter = (
            sidebar_category.lower() if sidebar_category != "All" else None
        )
        color_filter = [c.lower() for c in sidebar_colors] if sidebar_colors else None

        with st.spinner("🤖 AI agent reasoning... (intent → search → filter → rank)"):
            result = _call_search_api(
                api_url=sidebar_api_url,
                query=text_query or None,
                image_base64=image_b64,
                category=category_filter,
                budget_max=float(sidebar_budget),
                colors=color_filter or [],
                in_stock_only=sidebar_in_stock,
                limit=5,
            )

        if result is not None:
            st.session_state["last_results"] = result
            st.session_state["last_query_text"] = text_query

# ── Results Section ───────────────────────────────────────────────────────────

if "last_results" in st.session_state:
    result_data = st.session_state["last_results"]
    products: List[Dict[str, Any]] = result_data.get("results", [])
    total_found = result_data.get("total_found", 0)
    resp_ms = result_data.get("response_time_ms", 0)
    last_q = st.session_state.get("last_query_text", "")

    st.markdown('<div class="premium-divider"></div>', unsafe_allow_html=True)

    if products:
        # Stats bar
        query_display = f' for "<em>{last_q}</em>"' if last_q else ""
        st.markdown(
            f'<div class="results-stats">'
            f'<span class="stat-item">✨ <span class="stat-value">{total_found}</span> products matched{query_display}</span>'
            f'<span class="stat-item">Showing top <span class="stat-value">{len(products)}</span></span>'
            f'<span class="stat-item">⚡ <span class="stat-value">{resp_ms}ms</span></span>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # Product cards
        for i, prod in enumerate(products):
            _display_product_card(prod, i)
    else:
        st.warning(
            "No products matched your constraints. "
            "Try increasing the budget or removing color filters."
        )

# ── Footer ────────────────────────────────────────────────────────────────────

st.markdown(
    '<div class="footer">'
    'Omni-Stylist · Built with ❤️ for Hack2Skill AWS Hackathon · '
    'Powered by Amazon Bedrock, OpenSearch & LangGraph'
    '</div>',
    unsafe_allow_html=True,
)
