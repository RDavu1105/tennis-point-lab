import streamlit as st

st.set_page_config(page_title="Tennis Point Lab", page_icon="🎾", layout="wide")

pages = st.navigation([
    st.Page("career_explorer.py", title="Career Explorer", icon="📊", default=True),
    st.Page("views/1_Match_Win_Probability.py", title="Match Win Probability", icon="📈", url_path="Match_Win_Probability"),
    st.Page("views/2_Point_Replay.py", title="Point Replay", icon="🎾", url_path="Point_Replay"),
])
pages.run()
