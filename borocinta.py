import streamlit as st
import requests
from datetime import datetime, timedelta, timezone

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


# Fetch Data Button
if st.button("Fetch Data"):
    start_date = (datetime.now(timezone.utc) - timedelta(days=int(days))).strftime("%Y-%m-%dT%H:%M:%SZ")
    all_results = []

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
            subs = subs_by_channel.get(video["snippet"]["channelId"], 0)
            if subs < max_subs:
                all_results.append({
                    "Keyword": keyword,
                    "Title": video["snippet"].get("title", "N/A"),
                    "Description": video["snippet"].get("description", "")[:200],
                    "URL": f"https://www.youtube.com/watch?v={vid}",
                    "Views": views_by_video.get(vid, 0),
                    "Subscribers": subs,
                })

    # Display results
    if all_results:
        all_results.sort(key=lambda r: r["Views"], reverse=True)
        st.success(f"Found {len(all_results)} results across all keywords!")
        for result in all_results:
            st.markdown(
                f"**Title:** {result['Title']}  \n"
                f"**Keyword:** {result['Keyword']}  \n"
                f"**Description:** {result['Description']}  \n"
                f"**URL:** [Watch Video]({result['URL']})  \n"
                f"**Views:** {result['Views']:,}  \n"
                f"**Subscribers:** {result['Subscribers']:,}"
            )
            st.write("---")
    else:
        st.warning(f"No results found for channels with fewer than {max_subs:,} subscribers.")
