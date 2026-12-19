import io
import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta, timezone
from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

# YouTube API Key (Streamlit > Settings > Secrets থেকে আসে)
API_KEY = st.secrets["API_KEY"]

YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_VIDEO_URL = "https://www.googleapis.com/youtube/v3/videos"
YOUTUBE_CHANNEL_URL = "https://www.googleapis.com/youtube/v3/channels"

# Streamlit App Title
st.title("YouTube Viral Topics Tool")

# Input Fields
days = st.number_input("Enter Days to Search (1-30):", min_value=1, max_value=30, value=5)
max_subs = st.number_input("Max channel subscribers:", min_value=0, value=3000, step=1000)

# List of broader keywords (Boro Cinta)
default_keywords = [
    "How Ancient Humans Survived", "Prehistoric Humans Daily Life", "Early Humans Survival", "Ice Age Humans",
    "Ancient People Without Technology", "Disturbing History Facts", "Dark History Explained", "Strange History",
    "Ancient Egypt Secrets", "Ancient Rome Daily Life", "Medieval Life Brutal", "Lost Ancient Civilizations",
    "Unsolved Historical Mysteries", "Secret History of Empires", "Rise and Fall of Empires",
    "Ancient Megastructures", "How Was It Built Ancient", "Ancient Engineering Secrets",
    "Geopolitics Explained", "Why This Country", "History Stickman Animation", "Animated History Explained",
    "প্রাচীন মানুষ", "ইতিহাসের রহস্য", "প্রাচীন সভ্যতা", "ভূরাজনীতি",
]

keywords_text = st.text_area(
    "Keywords (one per line):",
    value="\n".join(default_keywords),
    height=250,
)
keywords = [k.strip() for k in keywords_text.splitlines() if k.strip()]


def call_api(url, params):
    """Call the YouTube API and stop the app with the real error message if it fails."""
    data = requests.get(url, params=params, timeout=30).json()
    if "error" in data:
        st.error(f"API Error: {data['error'].get('message', data['error'])}")
        st.stop()
    return data


def add_hyperlink(paragraph, url, text):
    """Add a clickable link to a Word paragraph."""
    r_id = paragraph.part.relate_to(
        url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True
    )
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    rpr.append(color)
    rpr.append(underline)
    run.append(rpr)
    t = OxmlElement("w:t")
    t.text = text
    run.append(t)
    link.append(run)
    paragraph._p.append(link)


def make_word(results, info):
    doc = Document()
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading("Boro Cinta – Viral Topics", level=1)
    doc.add_paragraph(info)
    for n, r in enumerate(results, 1):
        doc.add_heading(f"{n}. {r['Title']}", level=3)
        p = doc.add_paragraph()
        p.add_run("Views: ").bold = True
        p.add_run(f"{r['Views']:,}    ")
        p.add_run("Subscribers: ").bold = True
        p.add_run(f"{r['Subscribers']:,}    ")
        p.add_run("Published: ").bold = True
        p.add_run(r["Published"])
        p = doc.add_paragraph()
        p.add_run("Keyword: ").bold = True
        p.add_run(r["Keyword"])
        p = doc.add_paragraph()
        p.add_run("Link: ").bold = True
        add_hyperlink(p, r["URL"], r["URL"])
        if r["Description"]:
            d = doc.add_paragraph(r["Description"])
            d.runs[0].font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def make_excel(results):
    df = pd.DataFrame(results)[["Title", "Views", "Subscribers", "Published", "Keyword", "URL", "Description"]]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Viral Topics")
        ws = writer.sheets["Viral Topics"]
        for col, width in zip("ABCDEFG", [60, 12, 13, 12, 30, 45, 60]):
            ws.column_dimensions[col].width = width
        for row in range(2, len(df) + 2):
            cell = ws[f"F{row}"]
            cell.hyperlink = cell.value
            cell.style = "Hyperlink"
    return buf.getvalue()


# Fetch Data Button
if st.button("Fetch Data"):
    start_date = (datetime.now(timezone.utc) - timedelta(days=int(days))).strftime("%Y-%m-%dT%H:%M:%SZ")
    all_results = []
    seen = set()

    for keyword in keywords:
        st.write(f"Searching for keyword: {keyword}")

        data = call_api(YOUTUBE_SEARCH_URL, {
            "part": "snippet",
            "q": keyword,
            "type": "video",
            "order": "viewCount",
            "publishedAfter": start_date,
            "maxResults": 5,
            "key": API_KEY,
        })

        videos = [v for v in data.get("items", []) if v.get("id", {}).get("videoId")]
        if not videos:
            st.warning(f"No videos found for keyword: {keyword}")
            continue

        video_ids = [v["id"]["videoId"] for v in videos]
        channel_ids = list({v["snippet"]["channelId"] for v in videos})

        stats_data = call_api(YOUTUBE_VIDEO_URL, {"part": "statistics", "id": ",".join(video_ids), "key": API_KEY})
        channel_data = call_api(YOUTUBE_CHANNEL_URL, {"part": "statistics", "id": ",".join(channel_ids), "key": API_KEY})

        # Match by ID so each video gets its own views and its own channel's subscribers
        views_by_video = {i["id"]: int(i["statistics"].get("viewCount", 0)) for i in stats_data.get("items", [])}
        subs_by_channel = {i["id"]: int(i["statistics"].get("subscriberCount", 0)) for i in channel_data.get("items", [])}

        for video in videos:
            vid = video["id"]["videoId"]
            if vid in seen:  # same video found by two keywords: keep it once
                continue
            subs = subs_by_channel.get(video["snippet"]["channelId"], 0)
            if subs < max_subs:
                seen.add(vid)
                all_results.append({
                    "Keyword": keyword,
                    "Title": video["snippet"].get("title", "N/A"),
                    "Description": video["snippet"].get("description", "")[:200],
                    "URL": f"https://www.youtube.com/watch?v={vid}",
                    "Views": views_by_video.get(vid, 0),
                    "Subscribers": subs,
                    "Published": video["snippet"].get("publishedAt", "")[:10],
                })

    all_results.sort(key=lambda r: r["Views"], reverse=True)
    # Keep results so they stay on screen when a download button is clicked
    st.session_state["results"] = all_results
    st.session_state["info"] = (
        f"Searched on {datetime.now().strftime('%d %B %Y')} · last {int(days)} days · "
        f"channels under {int(max_subs):,} subscribers · {len(keywords)} keywords"
    )

# Display results
if "results" in st.session_state:
    results = st.session_state["results"]
    if results:
        st.success(f"Found {len(results)} results across all keywords!")

        today = datetime.now().strftime("%Y-%m-%d")
        col1, col2 = st.columns(2)
        col1.download_button(
            "📄 Download Word (.docx)",
            data=make_word(results, st.session_state["info"]),
            file_name=f"Viral_Topics_{today}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        col2.download_button(
            "📊 Download Excel (.xlsx)",
            data=make_excel(results),
            file_name=f"Viral_Topics_{today}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

        for result in results:
            st.markdown(
                f"**Title:** {result['Title']}  \n"
                f"**Keyword:** {result['Keyword']}  \n"
                f"**Description:** {result['Description']}  \n"
                f"**URL:** [Watch Video]({result['URL']})  \n"
                f"**Views:** {result['Views']:,}  \n"
                f"**Subscribers:** {result['Subscribers']:,}  \n"
                f"**Published:** {result['Published']}"
            )
            st.write("---")
    else:
        st.warning("No results found for channels under the subscriber limit.")
