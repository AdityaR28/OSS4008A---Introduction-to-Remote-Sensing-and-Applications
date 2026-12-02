
import streamlit as st
import ee

from streamlit_folium import st_folium

from mapping import create_crop_map, crop_classes
from ai_assistant import ask_groq


# ------------------------------------------------------------
# 1. PAGE CONFIGURATION
# ------------------------------------------------------------

st.set_page_config(
    page_title="AAFC Annual Crop Inventory",
    page_icon="🌾",
    layout="wide"
)

st.title("AAFC Annual Crop Inventory")

st.caption(
    "Explore Canada's agricultural land cover using "
    "Agriculture and Agri-Food Canada's annual data."
)


# ------------------------------------------------------------
# 2. GOOGLE EARTH ENGINE INITIALIZATION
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
# 3. SESSION STATE INITIALIZATION
# ------------------------------------------------------------

if "layer_ids" not in st.session_state:

    st.session_state.layer_ids = [0]

    st.session_state.next_layer_id = 1

    # First layer defaults to All Classes
    st.session_state["classification_0"] = "All Classes"


# ------------------------------------------------------------
# 4. ADD AND REMOVE CLASSIFICATION CALLBACKS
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
# 5. SIDEBAR MAP CONTROLS
# ------------------------------------------------------------

st.sidebar.title("Map Controls")

st.sidebar.markdown(
    "Choose the inventory year and up to four crop classifications."
)

# Inventory year
year = st.sidebar.select_slider(
    "Inventory Year",
    options=list(range(2011, 2026)),
    value=2024
)

st.sidebar.markdown("---")

st.sidebar.subheader("Crop Classifications")

st.sidebar.caption(
    "Add up to four classifications to display on the map."
)


# ------------------------------------------------------------
# 6. DYNAMIC CLASSIFICATION SELECTORS
# ------------------------------------------------------------

selected_classes = []

for layer_id in st.session_state.layer_ids:

    widget_key = f"classification_{layer_id}"

    # Current selection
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

    # Prevent duplicate selections
    available_classes = [
        "All Classes"
    ] + [
        name
        for name in crop_classes.keys()
        if name not in other_selections
    ]

    # Preserve current selection
    options = ["Select a classification"]

    if current_value in available_classes:
        options.append(current_value)

    options += [
        name
        for name in available_classes
        if name != current_value
    ]

    # Create selector and remove button
    col1, col2 = st.sidebar.columns([5, 1])

    with col1:

        selected_class = st.selectbox(
            f"Classification {layer_id + 1}",
            options,
            key=widget_key
        )

    with col2:

        st.write("")

        st.button(
            "✕",
            key=f"remove_{layer_id}",
            help="Remove this classification",
            on_click=remove_classification,
            args=(layer_id,)
        )

    if selected_class != "Select a classification":

        selected_classes.append(selected_class)


# ------------------------------------------------------------
# 7. ADD CLASSIFICATION BUTTON
# ------------------------------------------------------------

st.sidebar.button(
    "＋ Add Classification",
    on_click=add_classification,
    disabled=len(st.session_state.layer_ids) >= 4,
    use_container_width=True
)

st.sidebar.caption(
    f"{len(st.session_state.layer_ids)} / 4 classification selectors"
)

st.sidebar.markdown("---")

st.sidebar.caption(
    "Source: AAFC Annual Crop Inventory"
)


# ------------------------------------------------------------
# 8. MAIN LAYOUT
# ------------------------------------------------------------

map_column, ai_column = st.columns(
    [2, 1],
    gap="large"
)


# ------------------------------------------------------------
# 9. MAP DISPLAY
# ------------------------------------------------------------

with map_column:

    st.subheader("Canada Crop Inventory")

    st.write(f"**Inventory Year:** {year}")

    if selected_classes:

        st.write(
            "**Selected Classifications:** "
            + ", ".join(selected_classes)
        )

    else:

        st.info("Add a crop classification to display on the map.")

    if ee_ready:

        try:

            crop_map = create_crop_map(
                year,
                selected_classes
            )

            # Unique key ensures map refreshes when selections change
            map_key = (
                f"crop_map_{year}_"
                + "_".join(selected_classes)
            )

            st_folium(
                crop_map,
                key=map_key,
                width=None,
                height=600,
                returned_objects=[]
            )

        except Exception as e:

            st.error("Unable to load the crop inventory map.")
            st.exception(e)

    else:

        st.warning(
            "Map unavailable. Check Earth Engine authentication."
        )


# ------------------------------------------------------------
# 10. AI ASSISTANT
# ------------------------------------------------------------

with ai_column:

    st.subheader("AI Crop Assistant")

    st.write(
        "Ask questions about Canadian agriculture, "
        "crop production and crop inventory."
    )

    # Initialize conversation history
    if "chat_history" not in st.session_state:

        st.session_state.chat_history = []

    # Clear conversation
    if st.button("Clear Chat"):

        st.session_state.chat_history = []

        st.rerun()

    # Display conversation history
    for message in st.session_state.chat_history:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

    # User question
    question = st.chat_input("Ask a question...")

    if question:

        st.session_state.chat_history.append(
            {
                "role": "user",
                "content": question
            }
        )

        with st.chat_message("user"):

            st.markdown(question)

        # Generate AI response
        with st.chat_message("assistant"):

            with st.spinner("Thinking..."):

                try:

                    answer = ask_groq(
                        question,
                        year=year,
                        selected_class=selected_classes
                    )

                    if not answer:

                        answer = (
                            "The AI returned an empty response."
                        )

                except Exception as e:

                    answer = f"AI error: {str(e)}"

                st.markdown(answer)

        st.session_state.chat_history.append(
            {
                "role": "assistant",
                "content": answer
            }
        )


# ------------------------------------------------------------
# 11. FOOTER
# ------------------------------------------------------------

st.markdown("---")

st.caption(
    "AAFC Annual Crop Inventory | "
    "Agriculture and Agri-Food Canada"
)
