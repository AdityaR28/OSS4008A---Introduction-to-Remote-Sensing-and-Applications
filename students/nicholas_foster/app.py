


import streamlit as st
import ee
import calendar

from streamlit_folium import st_folium

from mapping import (
    create_crop_map,
    crop_classes,
    add_drought_layer
)

from ai_assistant import ask_groq


# ------------------------------------------------------------
# 1. PAGE CONFIGURATION
# ------------------------------------------------------------

st.set_page_config(
    page_title="AAFC Annual Crop Inventory",
    page_icon="🌾",
    layout="wide"
)


# ------------------------------------------------------------
# 2. COMPACT WEBSITE STYLING
# ------------------------------------------------------------

st.markdown("""
<style>
    .block-container {
        padding-top: 0.8rem;
        padding-bottom: 0rem;
        padding-left: 1.5rem;
        padding-right: 1.5rem;
        max-width: 100%;
    }

    div[data-testid="stVerticalBlock"] {
        gap: 0.4rem;
    }

    h1 {
        font-size: 1.65rem !important;
        margin-bottom: 0rem !important;
    }

    h2 {
        font-size: 1.25rem !important;
        margin-bottom: 0rem !important;
    }

    h3 {
        font-size: 1.05rem !important;
        margin-bottom: 0rem !important;
    }

    .stCaption {
        font-size: 0.8rem;
    }

    .stButton button {
        padding: 0.2rem 0.5rem;
        min-height: 1.9rem;
        font-size: 0.85rem;
    }

    .stSelectbox,
    .stTextInput {
        margin-bottom: 0rem;
    }

    hr {
        margin-top: 0.4rem;
        margin-bottom: 0.4rem;
    }
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------
# 3. PAGE TITLE
# ------------------------------------------------------------

st.markdown("## 🌾 AAFC Annual Crop Inventory")

st.markdown(
    """
    <p style="font-size: 24px; color: #FFFFFF; text-align: center;">
        Explore Canada's agricultural land.
    </p>
    """,
    unsafe_allow_html=True
)


# ------------------------------------------------------------
# 4. GOOGLE EARTH ENGINE INITIALIZATION
# ------------------------------------------------------------

@st.cache_resource
def initialize_earth_engine():
    ee.Initialize(project="oss4008project")
    return True


try:
    initialize_earth_engine()
    ee_ready = True

except Exception as e:
    ee_ready = False
    st.error("Google Earth Engine could not initialize.")
    st.exception(e)


# ------------------------------------------------------------
# 5. SESSION STATE INITIALIZATION
# ------------------------------------------------------------

if "layer_ids" not in st.session_state:
    st.session_state.layer_ids = [0]
    st.session_state.next_layer_id = 1
    st.session_state["classification_0"] = "All Classes"

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# The controls are displayed below the map, so read their current
# values from session state before building the map.
year = st.session_state.get("inventory_year", 2011)
show_drought = st.session_state.get("show_drought", False)

# Drought data is only available for inventory years 2021-2025.
if not (2021 <= year <= 2025):
    show_drought = False
    st.session_state["show_drought"] = False

selected_classes = [
    st.session_state.get(f"classification_{layer_id}")
    for layer_id in st.session_state.layer_ids
    if st.session_state.get(f"classification_{layer_id}")
    not in [None, "Select a classification"]
]

drought_year = year if show_drought else None


# ------------------------------------------------------------
# 6. ADD AND REMOVE CLASSIFICATION CALLBACKS
# ------------------------------------------------------------

def add_classification():
    if len(st.session_state.layer_ids) < 4:
        new_id = st.session_state.next_layer_id
        st.session_state.layer_ids.append(new_id)
        st.session_state.next_layer_id += 1


def remove_classification(layer_id):
    if layer_id in st.session_state.layer_ids:
        st.session_state.layer_ids.remove(layer_id)

    widget_key = f"classification_{layer_id}"

    if widget_key in st.session_state:
        del st.session_state[widget_key]


# ------------------------------------------------------------
# 7. AI ASSISTANT AND MAP LAYOUT
# ------------------------------------------------------------

ai_column, map_column = st.columns(
    [1, 2],
    gap="medium"
)


# ------------------------------------------------------------
# 8. AI CROP ASSISTANT - LEFT SIDE
# ------------------------------------------------------------

with ai_column:
    st.subheader("AI Crop Assistant")

    st.caption(
        "Ask questions about Canadian agriculture, "
        "crop production and crop inventory."
    )

    # Clear conversation
    if st.button("Clear Chat", use_container_width=True):
        st.session_state.chat_history = []
        st.rerun()

    # Chat history
    with st.container(height=300):
        for message in st.session_state.chat_history:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

    # User question
    with st.form("ai_chat_form", clear_on_submit=True):
        question = st.text_input(
            "Ask a question",
            placeholder="Ask about Canadian agriculture...",
            label_visibility="collapsed"
        )

        submitted = st.form_submit_button(
            "Send",
            use_container_width=True
        )

    if submitted and question.strip():
        st.session_state.chat_history.append(
            {
                "role": "user",
                "content": question
            }
        )

        with st.spinner("Searching and thinking..."):
            try:
                answer = ask_groq(
                    question,
                    year=year,
                    selected_class=selected_classes,
                    chat_history=st.session_state.chat_history[:-1]
                )

                if not answer:
                    answer = "The AI returned an empty response."

            except Exception as e:
                answer = f"AI error: {str(e)}"

        st.session_state.chat_history.append(
            {
                "role": "assistant",
                "content": answer
            }
        )

        st.rerun()


# ------------------------------------------------------------
# 9. CROP INVENTORY MAP - RIGHT SIDE
# ------------------------------------------------------------

with map_column:
    st.subheader("Canada Crop Inventory")

    st.caption(f"Inventory Year: {year}")

    if selected_classes:
        st.write(
            "**Selected Classifications:** "
            + ", ".join(selected_classes)
        )
    else:
        st.info("Select a crop classification in Map Controls.")

    if ee_ready:
        try:
            # Create crop inventory map
            crop_map = create_crop_map(
                year,
                selected_classes
            )

            if crop_map is None:
                raise ValueError("create_crop_map() returned None.")

            # Add drought overlay
            if show_drought:
                with st.spinner("Loading drought conditions..."):
                    drought_map = add_drought_layer(
                        crop_map,
                        drought_year
                    )

                    if drought_map is None:
                        raise ValueError(
                            "add_drought_layer() returned None. "
                            "Check mapping.py."
                        )

                    crop_map = drought_map

            # Generate map key
            map_key = (
                f"map_{year}_"
                + "_".join(selected_classes)
                + f"_{show_drought}"
                + f"_{drought_year}"
            )

            # Display map
            st_folium(
                crop_map,
                key=map_key,
                width=None,
                height=350,
                returned_objects=[]
            )

            # ------------------------------------------------
            # CROP CLASSIFICATION LEGEND
            # ------------------------------------------------

            if selected_classes:
                st.markdown("#### Crop Classification Legend")

                # If All Classes is selected, show every class
                # from the crop_classes dictionary.
                if "All Classes" in selected_classes:
                    legend_classes = list(crop_classes.keys())
                else:
                    legend_classes = selected_classes

                legend_html = """
                <div style="
                    display: flex;
                    flex-wrap: wrap;
                    align-items: center;
                    gap: 12px;
                    padding: 5px 0 10px 0;
                ">
                """

                for class_name in legend_classes:
                    if class_name not in crop_classes:
                        continue

                    color = crop_classes[class_name][1]

                    legend_html += f"""
                    <div style="
                        display: flex;
                        align-items: center;
                        gap: 5px;
                        font-size: 12px;
                        color: white;
                        white-space: nowrap;
                    ">
                        <span style="
                            display: inline-block;
                            width: 16px;
                            height: 16px;
                            background-color: {color};
                            border: 1px solid #777;
                            border-radius: 3px;
                        "></span>
                        <span>{class_name}</span>
                    </div>
                    """

                legend_html += "</div>"

                # Estimate height based on the number of legend items
                legend_rows = max(1, (len(legend_classes) + 3) // 4)
                crop_legend_height = 25 + (legend_rows * 28)

                st.components.v1.html(
                    legend_html,
                    height=crop_legend_height,
                    scrolling=False
                )

            # ------------------------------------------------
            # DROUGHT SEVERITY LEGEND
            # ------------------------------------------------

            if show_drought:
                st.markdown("#### Drought Severity Legend")

                drought_legend_items = [
                    ("#4a7733", "Abnormally dry"),
                    ("#dfb73d", "Moderate drought"),
                    ("#b6a083", "Severe drought"),
                    ("#775412", "Extreme drought"),
                    ("#c24d1b", "Exceptional drought")
                ]

                drought_legend_html = """
                <div style="
                    display: flex;
                    flex-wrap: wrap;
                    align-items: center;
                    gap: 12px;
                    padding: 5px 0 10px 0;
                ">
                """

                for color, label in drought_legend_items:
                    drought_legend_html += f"""
                    <div style="
                        display: flex;
                        align-items: center;
                        gap: 5px;
                        font-size: 12px;
                        color: white;
                        white-space: nowrap;
                    ">
                        <span style="
                            display: inline-block;
                            width: 16px;
                            height: 16px;
                            background-color: {color};
                            border: 1px solid #777;
                            border-radius: 3px;
                        "></span>
                        <span>{label}</span>
                    </div>
                    """

                drought_legend_html += "</div>"

                st.components.v1.html(
                    drought_legend_html,
                    height=65,
                    scrolling=False
                )

        except Exception as e:
            st.error("Unable to load the agricultural map.")
            st.exception(e)

    else:
        st.warning("Map unavailable. Check Earth Engine authentication.")


# ------------------------------------------------------------
# 10. MAP CONTROLS - BELOW THE AI ASSISTANT AND MAP
# ------------------------------------------------------------

st.markdown("---")
st.subheader("Map Controls")

year_col, drought_col = st.columns([2, 1])

with year_col:
    year = st.select_slider(
        "Inventory Year",
        options=list(range(2011, 2026)),
        value=year,
        key="inventory_year"
    )

with drought_col:
    show_drought = st.checkbox(
        "Enable Drought Map (2021-2025)",
        value=show_drought,
        key="show_drought",
        disabled=not (2021 <= year <= 2025)
    )

# Crop classification settings
with st.expander(
    "Crop Classification Settings",
    expanded=False
):
    st.caption(
        "Choose up to four classifications to display on the map."
    )

    for layer_id in st.session_state.layer_ids:
        widget_key = f"classification_{layer_id}"

        current_value = st.session_state.get(
            widget_key,
            "Select a classification"
        )

        # Find selections used by other dropdowns
        other_selections = [
            st.session_state.get(f"classification_{other_id}")
            for other_id in st.session_state.layer_ids
            if other_id != layer_id
        ]

        # Prevent duplicate classifications
        available_classes = ["All Classes"] + [
            name
            for name in crop_classes.keys()
            if name not in other_selections
        ]

        options = ["Select a classification"]

        if current_value in available_classes:
            options.append(current_value)

        options += [
            name
            for name in available_classes
            if name != current_value
        ]

        selector_col, remove_col = st.columns(
            [8, 1],
            gap="small"
        )

        with selector_col:
            st.selectbox(
                f"Classification {layer_id + 1}",
                options,
                key=widget_key
            )

        with remove_col:
            st.write("")
            st.button(
                "✕",
                key=f"remove_{layer_id}",
                help="Remove classification",
                on_click=remove_classification,
                args=(layer_id,),
                disabled=len(st.session_state.layer_ids) == 1
            )

    # Add classification button
    add_col, count_col = st.columns([1, 3])

    with add_col:
        st.button(
            "＋ Add Classification",
            on_click=add_classification,
            disabled=len(st.session_state.layer_ids) >= 4,
            use_container_width=True
        )

    with count_col:
        st.caption(
            f"{len(st.session_state.layer_ids)} / 4 classifications"
        )


# ------------------------------------------------------------
# 11. FOOTER
# ------------------------------------------------------------

st.markdown("---")

st.caption(
    "AAFC Annual Crop Inventory | "
    "Agriculture and Agri-Food Canada"
)

