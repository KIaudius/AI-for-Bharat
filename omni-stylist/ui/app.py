"""
Omni-Stylist Streamlit Web Interface.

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
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────

st.markdown(
    """
    <style>
    .price-tag { font-size: 1.4rem; font-weight: 700; color: #2563eb; }
    .stock-ok  { background:#dcfce7;color:#166534;padding:2px 10px;
                 border-radius:20px;font-size:.8rem;font-weight:600; }
    .stock-low { background:#fef9c3;color:#854d0e;padding:2px 10px;
                 border-radius:20px;font-size:.8rem;font-weight:600; }
    .aws-badge { background:#f97316;color:white;padding:2px 8px;
                 border-radius:4px;font-size:.75rem;font-weight:600; }
    </style>
    """,
    unsafe_allow_html=True,
)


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


def _display_product_card(product: Dict[str, Any], idx: int) -> None:
    """Render a single product recommendation card."""
    img_col, info_col = st.columns([1, 2])

    with img_col:
        img_url = product.get("image_url", "")
        if img_url:
            try:
                st.image(img_url, width=200)
            except Exception:
                st.markdown("🖼️ *Image unavailable*")

    with info_col:
        name = product.get("name", "Unknown Product")
        price = product.get("price", 0.0)
        currency = product.get("currency", "USD")
        stock = int(product.get("stock_count", 0))
        relevance = product.get("relevance_score", 0.0)

        st.markdown(f"### {name}")

        if stock > 5:
            stock_html = f'<span class="stock-ok">✓ {stock} in stock</span>'
        elif stock > 0:
            stock_html = f'<span class="stock-low">⚠️ Only {stock} left</span>'
        else:
            stock_html = '<span style="color:red">✗ Out of stock</span>'

        st.markdown(
            f'<span class="price-tag">{currency} {price:.2f}</span> &nbsp; '
            f'{stock_html} &nbsp; '
            f'<small style="color:#6b7280;">Match score: {relevance:.0%}</small>',
            unsafe_allow_html=True,
        )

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

        c1, c2 = st.columns(2)
        pid = product.get("product_id", str(idx))
        with c1:
            if st.button("🔗 View Details", key=f"view_{pid}", use_container_width=True):
                st.info(f"Opening: {name}")
        with c2:
            if st.button(
                "🛒 Add to Cart",
                key=f"cart_{pid}",
                use_container_width=True,
                type="primary",
            ):
                st.success(f"Added **{name}** to cart!")

    st.divider()


# ── Header ────────────────────────────────────────────────────────────────────

col_h1, col_h2 = st.columns([3, 1])
with col_h1:
    st.title("🛍️ Omni-Stylist")
    st.markdown(
        "**AI-Powered Shopping Concierge** &nbsp;"
        '<span class="aws-badge">AWS Bedrock</span> &nbsp;'
        '<span class="aws-badge">OpenSearch</span> &nbsp;'
        '<span class="aws-badge">LangGraph</span>',
        unsafe_allow_html=True,
    )

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("🎯 Search Constraints")
    st.caption("Hard constraints — all results will satisfy these.")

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
        "**Architecture**\n"
        "- AWS Bedrock (Claude 3)\n"
        "- Amazon OpenSearch\n"
        "- S3 + CloudFront CDN\n"
        "- Lambda + API Gateway\n"
        "- LangGraph 6-node workflow"
    )

# ── Search inputs ─────────────────────────────────────────────────────────────

st.markdown("### Search")
main_col, img_col = st.columns([2, 1])

with main_col:
    text_query = st.text_input(
        "Describe what you're looking for",
        placeholder="e.g. blue dress for summer wedding under $100",
        label_visibility="visible",
        key="text_query_input",
    )
    st.caption(
        "**Try:** 'elegant floral midi dress for a wedding' · "
        "'lightweight puffer jacket for skiing' · 'white leather sneakers platform'"
    )

with img_col:
    uploaded_file = st.file_uploader(
        "Upload inspiration image (optional)",
        type=["jpg", "jpeg", "png", "webp"],
        key="image_upload",
    )
    if uploaded_file is not None:
        try:
            st.image(Image.open(uploaded_file), caption="Inspiration", use_container_width=True)
        except Exception:
            st.warning("Cannot preview image.")

# Demo quick-starts
with st.expander("🎬 Quick Demo Scenarios"):
    d1, d2, d3 = st.columns(3)
    scenario_query: Optional[str] = None
    with d1:
        if st.button("👗 Wedding Guest", use_container_width=True):
            scenario_query = "elegant floral midi dress for summer outdoor wedding"
    with d2:
        if st.button("🧥 Fall Office", use_container_width=True):
            scenario_query = "tailored blazer for professional work meetings"
    with d3:
        if st.button("🏃 Active Living", use_container_width=True):
            scenario_query = "breathable running shoes lightweight comfortable"

if scenario_query:
    text_query = scenario_query

# ── Search button ─────────────────────────────────────────────────────────────

if st.button("🔍 Search", type="primary", use_container_width=True):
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

# ── Results ───────────────────────────────────────────────────────────────────

if "last_results" in st.session_state:
    result_data = st.session_state["last_results"]
    products: List[Dict[str, Any]] = result_data.get("results", [])
    total_found = result_data.get("total_found", 0)
    resp_ms = result_data.get("response_time_ms", 0)
    last_q = st.session_state.get("last_query_text", "")

    st.markdown("---")
    if products:
        st.success(
            f"✨ **{total_found}** products matched · "
            f"Showing top **{len(products)}** · "
            f"⚡ {resp_ms}ms"
        )
        if last_q:
            st.markdown(f"Results for: *{last_q}*")
        for i, prod in enumerate(products):
            _display_product_card(prod, i)
    else:
        st.warning(
            "No products matched your constraints. "
            "Try increasing the budget or removing color filters."
        )
