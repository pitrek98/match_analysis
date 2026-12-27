import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from mplsoccer import Pitch
from statsbombpy import sb
from google import genai

# Page configuration
st.set_page_config(
    page_title="Match Analyst Hub | StatsBomb",
    layout="wide"
)

# ---------------------------------------------------------
# 1. DATA FETCHING AND CACHING
# ---------------------------------------------------------
@st.cache_data(show_spinner="Loading matches from StatsBomb...")
def load_matches(comp_id=43, season_id=106):
    matches = sb.matches(competition_id=comp_id, season_id=season_id)
    matches['label'] = (
        matches['home_team'] + " " + matches['home_score'].astype(str) +
        " - " + matches['away_score'].astype(str) + " " + matches['away_team'] +
        " (" + matches['match_date'].astype(str) + ")"
    )
    return matches.sort_values('match_date', ascending=False)

@st.cache_data(show_spinner="Loading match events...")
def load_events(match_id):
    return sb.events(match_id=match_id)

def format_time(minute, second):
    return f"{int(minute):02d}:{int(second):02d}"

# ---------------------------------------------------------
# 2. CONTROL PANEL (SIDEBAR)
# ---------------------------------------------------------
st.sidebar.title("Control Panel")

COMPETITIONS = {
    "FIFA World Cup 2022": (43, 106),
    "Champions League 2018/19 (Final)": (16, 4),
    "UEFA Euro 2020": (55, 43),
    "La Liga 2020/21": (11, 90),
}
selected_comp = st.sidebar.selectbox("1. Competition", list(COMPETITIONS.keys()))
comp_id, season_id = COMPETITIONS[selected_comp]

matches_df = load_matches(comp_id, season_id)
selected_match_label = st.sidebar.selectbox("2. Select match", matches_df['label'].tolist())
match_row = matches_df[matches_df['label'] == selected_match_label].iloc[0]
match_id = match_row['match_id']
home_team = match_row['home_team']
away_team = match_row['away_team']

events = load_events(match_id)

st.sidebar.subheader("Time and Data Filters")
max_min = int(events[events['period'] < 5]['minute'].max()) if not events.empty else 90
minute_range = st.sidebar.slider("Minute range", 0, max_min, (0, max_min))
exclude_penalties = st.sidebar.checkbox("Exclude in-game penalties", value=False)
only_open_play = st.sidebar.checkbox("Open-play shots only (no set pieces)", value=False)

st.sidebar.subheader("Chart Customization")
p_color, l_color, bg_color, text_color = "#2e8b57", "white", "#1b4d3e", "white"

col1, col2 = st.sidebar.columns(2)
with col1:
    home_color = st.color_picker(f"Color: {home_team[:10]}", "#75AADB")
with col2:
    away_color = st.color_picker(f"Color: {away_team[:10]}", "#EF4135")

XG_SCALE = 900

# ---------------------------------------------------------
# 3. HEADER AND KPIs
# ---------------------------------------------------------
# Extract all goals (excluding penalty shootout: period < 5) for the scoreboard header
def get_scorers_html(events_df, team_name):
    all_goals = events_df[
        (events_df['period'] < 5) &
        (
            ((events_df['type'] == 'Shot') & (events_df['shot_outcome'] == 'Goal') & (events_df['team'] == team_name)) |
            ((events_df['type'] == 'Own Goal For') & (events_df['team'] == team_name))
        )
    ].sort_values(['minute', 'second'])

    if all_goals.empty:
        return ""

    items = []
    for _, row in all_goals.iterrows():
        player_name = row['player'] if pd.notna(row.get('player')) else "Unknown"
        short_name = player_name.split()[-1]
        minute = int(row['minute'])
        tag = ""
        if row['type'] == 'Own Goal For':
            tag = " (OG)"
        elif row.get('shot_type') == 'Penalty':
            tag = " (P)"
        items.append(f"<div>{short_name} {minute}'{tag}</div>")
    return "".join(items)

home_scorers_html = get_scorers_html(events, home_team)
away_scorers_html = get_scorers_html(events, away_team)

st.markdown(
    f"""
    <div style="padding: 18px 24px 12px 24px; border-radius: 10px; background-color: #161B22; border: 1px solid #2A2E37; margin-bottom: 14px;">
        <div style="text-align: center; color: #9BA3AF; font-size: 13px; margin-bottom: 10px;">
            {selected_comp} &nbsp;|&nbsp; {match_row['match_date']} &nbsp;|&nbsp; Selected range: {minute_range[0]}' - {minute_range[1]}'
        </div>
        <div style="display: flex; justify-content: center; align-items: flex-start; gap: 36px;">
            <div style="flex: 1; text-align: right;">
                <div style="font-size: 26px; font-weight: 600; color: {home_color}; line-height: 1.2;">{home_team}</div>
                <div style="font-size: 13px; color: #CBD5E1; margin-top: 6px; line-height: 1.5;">
                    {home_scorers_html}
                </div>
            </div>
            <div style="text-align: center; min-width: 140px;">
                <div style="font-size: 52px; font-weight: 800; color: #FAFAFA; line-height: 1.0; letter-spacing: 2px;">
                    {match_row['home_score']} - {match_row['away_score']}
                </div>
            </div>
            <div style="flex: 1; text-align: left;">
                <div style="font-size: 26px; font-weight: 600; color: {away_color}; line-height: 1.2;">{away_team}</div>
                <div style="font-size: 13px; color: #CBD5E1; margin-top: 6px; line-height: 1.5;">
                    {away_scorers_html}
                </div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)
period_events = events[
    (events['period'] < 5) &
    (events['minute'] >= minute_range[0]) &
    (events['minute'] <= minute_range[1])
].copy()

shots = period_events[period_events['type'] == 'Shot'].copy()

if exclude_penalties:
    shots = shots[shots['shot_type'] != 'Penalty']
if only_open_play:
    shots = shots[shots['shot_type'] == 'Open Play']

shots['x'] = shots['location'].apply(lambda loc: loc[0])
shots['y'] = shots['location'].apply(lambda loc: loc[1])
shots['end_x'] = shots['shot_end_location'].apply(lambda loc: loc[0] if isinstance(loc, list) else None)
shots['end_y'] = shots['shot_end_location'].apply(lambda loc: loc[1] if isinstance(loc, list) else None)

home_shots = shots[shots['team'] == home_team].copy()
away_shots = shots[shots['team'] == away_team].copy()

m1, m2, m3, m4 = st.columns(4)
m1.metric(f"xG ({home_team})", f"{home_shots['shot_statsbomb_xg'].sum():.2f}", f"{len(home_shots)} shots")
m2.metric(f"xG ({away_team})", f"{away_shots['shot_statsbomb_xg'].sum():.2f}", f"{len(away_shots)} shots")
m3.metric("Shots on target", f"{len(shots[shots['shot_outcome'].isin(['Goal', 'Saved'])])}")
m4.metric("Goals in range", f"{len(shots[shots['shot_outcome'] == 'Goal'])}")

# ---------------------------------------------------------
# 4. VISUALIZATION TABS
# ---------------------------------------------------------
tab0, tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "Match Stats",
    "Shot Map",
    "Momentum (xG Flow)",
    "Player Heatmap",
    "Pass Network",
    "Shots Table",
    "AI Briefing"
])

# --- TAB 0: MATCH STATS (DEFAULT TV-STYLE VIEW) ---
with tab0:
    st.subheader("Full Match Statistics")

    def compute_team_stats(ev_df, sh_df, team_name):
        t_ev = ev_df[ev_df['team'] == team_name]
        t_sh = sh_df[sh_df['team'] == team_name]

        # Shots & xG
        total_shots = len(t_sh)
        on_target = len(t_sh[t_sh['shot_outcome'].isin(['Goal', 'Saved'])])
        off_target = len(t_sh[t_sh['shot_outcome'].isin(['Off T', 'Wayward', 'Post'])])
        blocked = len(t_sh[t_sh['shot_outcome'] == 'Blocked'])
        woodwork = len(t_sh[t_sh['shot_outcome'] == 'Post'])
        in_box = len(t_sh[t_sh['x'] >= 102]) if total_shots > 0 else 0
        out_box = len(t_sh[t_sh['x'] < 102]) if total_shots > 0 else 0
        xg = float(t_sh['shot_statsbomb_xg'].sum()) if total_shots > 0 else 0.0
        np_xg = float(t_sh[t_sh['shot_type'] != 'Penalty']['shot_statsbomb_xg'].sum()) if total_shots > 0 else 0.0
        avg_xg = (xg / total_shots) if total_shots > 0 else 0.0

        # Passing & Attack
        passes = t_ev[t_ev['type'] == 'Pass'].copy()
        total_passes = len(passes)
        acc_passes = int(passes['pass_outcome'].isna().sum()) if total_passes > 0 else 0
        pass_acc = (acc_passes / total_passes * 100) if total_passes > 0 else 0.0

        final_third = 0
        if total_passes > 0:
            px = passes['location'].apply(lambda l: l[0] if isinstance(l, list) else np.nan)
            final_third = int((px >= 80).sum())

        crosses = int(passes['pass_cross'].notna().sum()) if ('pass_cross' in passes.columns and total_passes > 0) else 0
        corners = int((passes['pass_type'] == 'Corner').sum()) if ('pass_type' in passes.columns and total_passes > 0) else 0
        offsides = int((t_ev['type'] == 'Offside').sum())
        dribbles = t_ev[t_ev['type'] == 'Dribble']
        dribbles_won = int((dribbles['dribble_outcome'] == 'Complete').sum()) if ('dribble_outcome' in dribbles.columns and not dribbles.empty) else 0

        # Defense & Discipline
        pressures = int((t_ev['type'] == 'Pressure').sum())
        interceptions = int((t_ev['type'] == 'Interception').sum())
        recoveries = int((t_ev['type'] == 'Ball Recovery').sum())
        duels = int((t_ev['type'] == 'Duel').sum())
        tackles = int((t_ev['duel_type'] == 'Tackle').sum()) if 'duel_type' in t_ev.columns else 0
        clearances = int((t_ev['type'] == 'Clearance').sum())
        fouls = int((t_ev['type'] == 'Foul Committed').sum())

        yellows = 0
        reds = 0
        if 'foul_committed_card' in t_ev.columns:
            yellows += int(t_ev['foul_committed_card'].isin(['Yellow Card', 'Second Yellow']).sum())
            reds += int(t_ev['foul_committed_card'].isin(['Red Card', 'Second Yellow']).sum())
        if 'bad_behaviour_card' in t_ev.columns:
            yellows += int(t_ev['bad_behaviour_card'].isin(['Yellow Card', 'Second Yellow']).sum())
            reds += int(t_ev['bad_behaviour_card'].isin(['Red Card', 'Second Yellow']).sum())

        # Saves
        gk_saves = int((t_ev['type'] == 'Goal Keeper').sum()) if 'goalkeeper_outcome' not in t_ev.columns else int(
            t_ev[(t_ev['type'] == 'Goal Keeper') & (t_ev['goalkeeper_type'].isin(['Shot Saved', 'Shot Saved to Post', 'Save']))].shape[0]
        )

        return {
            "total_shots": total_shots,
            "on_target": on_target,
            "off_target": off_target,
            "blocked": blocked,
            "woodwork": woodwork,
            "in_box": in_box,
            "out_box": out_box,
            "xg": xg,
            "np_xg": np_xg,
            "avg_xg": avg_xg,
            "total_passes": total_passes,
            "acc_passes": acc_passes,
            "pass_acc": pass_acc,
            "final_third": final_third,
            "crosses": crosses,
            "corners": corners,
            "offsides": offsides,
            "dribbles_won": dribbles_won,
            "pressures": pressures,
            "interceptions": interceptions,
            "recoveries": recoveries,
            "duels": duels,
            "tackles": tackles,
            "clearances": clearances,
            "fouls": fouls,
            "yellows": yellows,
            "reds": reds,
            "gk_saves": gk_saves,
        }

    h_stats = compute_team_stats(period_events, shots, home_team)
    a_stats = compute_team_stats(period_events, shots, away_team)

    total_p = h_stats["total_passes"] + a_stats["total_passes"]
    h_poss = round((h_stats["total_passes"] / total_p) * 100) if total_p > 0 else 50
    a_poss = 100 - h_poss if total_p > 0 else 50

    def render_stat_row(label, h_val, a_val, h_fmt=None, a_fmt=None):
        h_text = h_fmt if h_fmt is not None else str(h_val)
        a_text = a_fmt if a_fmt is not None else str(a_val)
        total = float(h_val) + float(a_val)
        h_pct = (float(h_val) / total * 100) if total > 0 else 50.0
        a_pct = 100.0 - h_pct if total > 0 else 50.0

        st.markdown(
            f"""
            <div style="margin-bottom: 14px;">
                <div style="display: flex; justify-content: space-between; align-items: center; font-size: 16px; margin-bottom: 4px;">
                    <span style="font-weight: 700; width: 20%; text-align: left;">{h_text}</span>
                    <span style="color: #B0B7C3; width: 60%; text-align: center; font-size: 14px;">{label}</span>
                    <span style="font-weight: 700; width: 20%; text-align: right;">{a_text}</span>
                </div>
                <div style="display: flex; height: 7px; border-radius: 4px; overflow: hidden; background-color: #2A2E37;">
                    <div style="width: {h_pct:.1f}%; background-color: {home_color};"></div>
                    <div style="width: {a_pct:.1f}%; background-color: {away_color};"></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

    hdr_l, hdr_c, hdr_r = st.columns([1, 2, 1])
    with hdr_l:
        st.markdown(f"<h3 style='color: {home_color}; margin-bottom: 0;'>{home_team}</h3>", unsafe_allow_html=True)
    with hdr_r:
        st.markdown(f"<h3 style='color: {away_color}; text-align: right; margin-bottom: 0;'>{away_team}</h3>", unsafe_allow_html=True)

    st.divider()

    st.markdown("#### Overview")
    render_stat_row("Ball possession (est. by pass share)", h_poss, a_poss, f"{h_poss}%", f"{a_poss}%")
    render_stat_row("Expected goals (xG)", h_stats["xg"], a_stats["xg"], f"{h_stats['xg']:.2f}", f"{a_stats['xg']:.2f}")
    render_stat_row("Non-penalty xG (npxG)", h_stats["np_xg"], a_stats["np_xg"], f"{h_stats['np_xg']:.2f}", f"{a_stats['np_xg']:.2f}")
    render_stat_row("Average xG per shot", h_stats["avg_xg"], a_stats["avg_xg"], f"{h_stats['avg_xg']:.2f}", f"{a_stats['avg_xg']:.2f}")

    st.divider()
    st.markdown("#### Shooting")
    render_stat_row("Total shots", h_stats["total_shots"], a_stats["total_shots"])
    render_stat_row("Shots on target", h_stats["on_target"], a_stats["on_target"])
    render_stat_row("Shots off target", h_stats["off_target"], a_stats["off_target"])
    render_stat_row("Blocked shots", h_stats["blocked"], a_stats["blocked"])
    render_stat_row("Hit woodwork", h_stats["woodwork"], a_stats["woodwork"])
    render_stat_row("Shots inside the box", h_stats["in_box"], a_stats["in_box"])
    render_stat_row("Shots outside the box", h_stats["out_box"], a_stats["out_box"])
    render_stat_row("Goalkeeper saves", h_stats["gk_saves"], a_stats["gk_saves"])

    st.divider()
    st.markdown("#### Passing and Attack")
    render_stat_row("Total passes", h_stats["total_passes"], a_stats["total_passes"])
    render_stat_row("Accurate passes", h_stats["acc_passes"], a_stats["acc_passes"])
    render_stat_row("Pass accuracy", h_stats["pass_acc"], a_stats["pass_acc"], f"{h_stats['pass_acc']:.1f}%", f"{a_stats['pass_acc']:.1f}%")
    render_stat_row("Final-third passes", h_stats["final_third"], a_stats["final_third"])
    render_stat_row("Crosses", h_stats["crosses"], a_stats["crosses"])
    render_stat_row("Corners", h_stats["corners"], a_stats["corners"])
    render_stat_row("Successful dribbles", h_stats["dribbles_won"], a_stats["dribbles_won"])
    render_stat_row("Offsides", h_stats["offsides"], a_stats["offsides"])

    st.divider()
    st.markdown("#### Defense and Discipline")
    render_stat_row("Pressures", h_stats["pressures"], a_stats["pressures"])
    render_stat_row("Tackles", h_stats["tackles"], a_stats["tackles"])
    render_stat_row("Interceptions", h_stats["interceptions"], a_stats["interceptions"])
    render_stat_row("Ball recoveries", h_stats["recoveries"], a_stats["recoveries"])
    render_stat_row("Clearances", h_stats["clearances"], a_stats["clearances"])
    render_stat_row("Duels", h_stats["duels"], a_stats["duels"])
    render_stat_row("Fouls committed", h_stats["fouls"], a_stats["fouls"])
    render_stat_row("Yellow cards", h_stats["yellows"], a_stats["yellows"])
    render_stat_row("Red cards", h_stats["reds"], a_stats["reds"])

# --- TAB 1: SHOT MAP ---
with tab1:
    show_arrows = st.checkbox("Show shot direction arrows", value=True, key="sm_show_arrows")

    away_plot = away_shots.copy()
    away_plot['x'] = 120 - away_plot['x']
    away_plot['y'] = 80 - away_plot['y']
    away_plot['end_x'] = 120 - away_plot['end_x']
    away_plot['end_y'] = 80 - away_plot['end_y']

    pitch = Pitch(pitch_type='statsbomb', pitch_color=p_color, line_color=l_color)
    fig, ax = pitch.draw(figsize=(12, 7.5))
    fig.set_facecolor(bg_color)

    def draw_team_shots(df, color, name):
        goals = df[df['shot_outcome'] == 'Goal']
        non_goals = df[df['shot_outcome'] != 'Goal']
        if show_arrows:
            pitch.arrows(non_goals['x'], non_goals['y'], non_goals['end_x'], non_goals['end_y'],
                         color=color, alpha=0.25, width=1.2, headwidth=4, headlength=4, ax=ax)
            pitch.arrows(goals['x'], goals['y'], goals['end_x'], goals['end_y'],
                         color='gold', alpha=0.95, width=2.2, headwidth=5, headlength=5, ax=ax)
        pitch.scatter(non_goals['x'], non_goals['y'],
                      s=non_goals['shot_statsbomb_xg'] * XG_SCALE + 60,
                      color=color, alpha=0.45, edgecolors='white', linewidth=1, ax=ax)
        pitch.scatter(goals['x'], goals['y'],
                      s=goals['shot_statsbomb_xg'] * XG_SCALE + 120,
                      color=color, edgecolors='gold', linewidth=2.2, marker='*',
                      label=f"{name} (Goals: {len(goals)})", ax=ax)

    draw_team_shots(home_shots, home_color, home_team)
    draw_team_shots(away_plot, away_color, away_team)

    ax.set_title(
        f"Shot Map ({minute_range[0]}'-{minute_range[1]}')  |  "
        f"{home_team} ({home_shots['shot_statsbomb_xg'].sum():.2f} xG) vs "
        f"{away_team} ({away_shots['shot_statsbomb_xg'].sum():.2f} xG)",
        color=text_color, fontsize=14, fontweight='bold', pad=12
    )
    ax.legend(loc='lower center', bbox_to_anchor=(0.5, -0.05), ncol=2, frameon=False, labelcolor=text_color)
    st.pyplot(fig)

# --- TAB 2: MOMENTUM / xG FLOW ---
with tab2:
    st.subheader("1. Cumulative xG (xG Flow)")
    fig_m, ax_m = plt.subplots(figsize=(12, 5.2))
    fig_m.set_facecolor(bg_color)
    ax_m.set_facecolor(p_color)

    for team, color in [(home_team, home_color), (away_team, away_color)]:
        t_shots = shots[shots['team'] == team].sort_values(['minute', 'second']).copy()
        mins = [minute_range[0]] + t_shots['minute'].tolist() + [minute_range[1]]
        xg_vals = [0] + t_shots['shot_statsbomb_xg'].cumsum().tolist()
        xg_vals.append(xg_vals[-1])

        ax_m.step(mins, xg_vals, where='post', color=color, linewidth=3, label=f"{team} (xG: {xg_vals[-1]:.2f})")

        t_goals = t_shots[t_shots['shot_outcome'] == 'Goal']
        if not t_goals.empty:
            goal_cum_xg = t_shots['shot_statsbomb_xg'].cumsum().loc[t_goals.index]
            ax_m.scatter(t_goals['minute'], goal_cum_xg, color='gold', edgecolor=color, s=180, zorder=5, linewidth=2)
            for m, g_xg, player in zip(t_goals['minute'], goal_cum_xg, t_goals['player']):
                short_name = player.split()[-1]
                ax_m.annotate(f"GOAL {short_name} ({m}')", (m, g_xg),
                              textcoords="offset points", xytext=(0, 12), ha='center',
                              color='white', fontsize=9, fontweight='bold')

    ax_m.axvline(45, color='white', linestyle='--', alpha=0.35, label="Half-time (45')")
    if minute_range[1] > 90:
        ax_m.axvline(90, color='white', linestyle=':', alpha=0.35, label="Full-time (90')")

    ax_m.set_xlabel("Match minute", color=text_color, fontsize=11)
    ax_m.set_ylabel("Cumulative xG", color=text_color, fontsize=11)
    ax_m.set_title("Cumulative Expected Goals (xG) with Goals Marked", color=text_color, fontsize=14, fontweight='bold')
    ax_m.tick_params(colors=text_color)
    ax_m.grid(color='white', alpha=0.1)
    ax_m.legend(facecolor=bg_color, edgecolor='none', labelcolor=text_color)
    st.pyplot(fig_m)

    st.divider()

    st.subheader("2. Action Dominance (5-Minute Intervals)")
    act_events = events[
        (events['period'] < 5) &
        (events['minute'] >= minute_range[0]) &
        (events['minute'] <= minute_range[1]) &
        (events['type'].isin(['Pass', 'Carry', 'Shot', 'Dribble']))
    ].copy()
    act_events['bin'] = (act_events['minute'] // 5) * 5

    h_counts = act_events[act_events['team'] == home_team].groupby('bin').size()
    a_counts = act_events[act_events['team'] == away_team].groupby('bin').size()
    bins = sorted(list(set(h_counts.index) | set(a_counts.index)))
    diff = [h_counts.get(b, 0) - a_counts.get(b, 0) for b in bins]

    fig_d, ax_d = plt.subplots(figsize=(12, 4.8))
    fig_d.set_facecolor(bg_color)
    ax_d.set_facecolor(p_color)

    colors = [home_color if val >= 0 else away_color for val in diff]
    ax_d.bar(bins, diff, width=4.2, color=colors, edgecolor='white', linewidth=0.5, alpha=0.85)
    ax_d.axhline(0, color='white', linewidth=1.2)
    ax_d.set_xlabel("Match minute (5-minute bins)", color=text_color)
    ax_d.set_ylabel(f"Action advantage ({home_team} + / {away_team} -)", color=text_color)
    ax_d.set_title("Match Momentum: Action Count Difference in 5-Minute Intervals", color=text_color, fontsize=14, fontweight='bold')
    ax_d.tick_params(colors=text_color)
    ax_d.grid(color='white', alpha=0.1, axis='y')
    st.pyplot(fig_d)

# --- TAB 3: PLAYER HEATMAP ---
with tab3:
    st.subheader("On-Pitch Activity Heatmap")
    hc1, hc2, hc3 = st.columns(3)
    with hc1:
        hm_team = st.selectbox("Select team", [home_team, away_team], key="hm_team")
    with hc2:
        team_players = sorted(events[(events['team'] == hm_team) & (events['player'].notna())]['player'].unique().tolist())
        hm_player = st.selectbox("Select player", ["Full team"] + team_players, key="hm_player")
    with hc3:
        hm_action = st.selectbox("Event type", [
            "All touches (Pass, Carry, Shot, Dribble, Ball Receipt*)",
            "Passes only (Pass)",
            "Defensive actions (Pressure, Duel, Interception, Ball Recovery)"
        ])

    hm_events = events[
        (events['team'] == hm_team) &
        (events['period'] < 5) &
        (events['minute'] >= minute_range[0]) &
        (events['minute'] <= minute_range[1]) &
        (events['location'].notna())
    ].copy()

    if hm_player != "Full team":
        hm_events = hm_events[hm_events['player'] == hm_player]

    if hm_action.startswith("All"):
        hm_events = hm_events[hm_events['type'].isin(['Pass', 'Carry', 'Shot', 'Dribble', 'Ball Receipt*'])]
    elif hm_action.startswith("Passes"):
        hm_events = hm_events[hm_events['type'] == 'Pass']
    else:
        hm_events = hm_events[hm_events['type'].isin(['Pressure', 'Duel', 'Interception', 'Ball Recovery', 'Tackle'])]

    if len(hm_events) < 5:
        st.warning("Not enough events for the selected player/filter (minimum 5) to draw a heatmap.")
    else:
        hm_events['x'] = hm_events['location'].apply(lambda loc: loc[0])
        hm_events['y'] = hm_events['location'].apply(lambda loc: loc[1])

        pitch_hm = Pitch(pitch_type='statsbomb', line_zorder=2, pitch_color=p_color, line_color='#efefef')
        fig_hm, ax_hm = pitch_hm.draw(figsize=(12, 7.5))
        fig_hm.set_facecolor(bg_color)

        pitch_hm.kdeplot(
            hm_events['x'], hm_events['y'], ax=ax_hm,
            fill=True, levels=50, thresh=0.05,
            cut=4, cmap="inferno", alpha=0.75
        )
        pitch_hm.scatter(hm_events['x'], hm_events['y'], s=12, color='white', alpha=0.25, zorder=3, ax=ax_hm)

        ax_hm.set_title(
            f"Heatmap: {hm_player} ({hm_team})  |  Events: {len(hm_events)}  |  Minutes {minute_range[0]}'-{minute_range[1]}'",
            color=text_color, fontsize=14, fontweight='bold', pad=12
        )
        st.pyplot(fig_hm)

# --- TAB 4: PASS NETWORK ---
with tab4:
    st.subheader("Pass Network")
    pn1, pn2, pn3 = st.columns(3)
    with pn1:
        pass_team = st.selectbox("Team for pass network", [home_team, away_team], key="pn_team")
    with pn2:
        min_passes = st.slider("Min. passes between pair", 1, 15, 3, key="pn_min_passes")
    with pn3:
        st.write("")
        stop_at_sub = st.checkbox("Up to first substitution only", value=True, key="pn_stop_sub")

    subs = events[(events['team'] == pass_team) & (events['type'] == 'Substitution')]
    end_minute = subs['minute'].min() if (stop_at_sub and not subs.empty) else minute_range[1]
    start_minute = minute_range[0]

    passes = events[
        (events['team'] == pass_team) &
        (events['type'] == 'Pass') &
        (events['pass_outcome'].isna()) &
        (events['minute'] >= start_minute) &
        (events['minute'] <= end_minute)
    ].copy()

    if len(passes) < 5:
        st.warning("Not enough completed passes in the selected time range to draw a pass network.")
    else:
        passes['x'] = passes['location'].apply(lambda loc: loc[0])
        passes['y'] = passes['location'].apply(lambda loc: loc[1])
        passes['passer'] = passes['player'].apply(lambda n: n.split()[-1])
        passes['recipient'] = passes['pass_recipient'].apply(lambda n: n.split()[-1])

        avg_loc = passes.groupby('passer').agg(x=('x', 'mean'), y=('y', 'mean'), count=('x', 'count')).reset_index()
        passes['pair'] = passes.apply(lambda r: tuple(sorted([r['passer'], r['recipient']])), axis=1)
        pass_between = passes.groupby('pair').size().reset_index(name='pass_count')
        pass_between = pass_between[pass_between['pass_count'] >= min_passes].copy()

        pass_between['passer'] = pass_between['pair'].apply(lambda x: x[0])
        pass_between['recipient'] = pass_between['pair'].apply(lambda x: x[1])
        pass_between = pass_between.merge(avg_loc[['passer', 'x', 'y']], on='passer')
        pass_between = pass_between.merge(avg_loc[['passer', 'x', 'y']], left_on='recipient', right_on='passer', suffixes=('', '_end'))

        team_color = home_color if pass_team == home_team else away_color
        pitch_net = Pitch(pitch_type='statsbomb', pitch_color=p_color, line_color=l_color)
        fig2, ax2 = pitch_net.draw(figsize=(12, 7.5))
        fig2.set_facecolor(bg_color)

        if not pass_between.empty:
            max_p = pass_between['pass_count'].max()
            for _, row in pass_between.iterrows():
                lw = (row['pass_count'] / max_p) * 10 + 1
                alpha = 0.2 + (row['pass_count'] / max_p) * 0.7
                pitch_net.lines(row['x'], row['y'], row['x_end'], row['y_end'],
                                lw=lw, color=team_color, alpha=alpha, zorder=1, ax=ax2)

        sizes = (avg_loc['count'] / avg_loc['count'].max()) * 1400 + 300
        pitch_net.scatter(avg_loc['x'], avg_loc['y'], s=sizes, color=team_color,
                          edgecolors='white', linewidth=2, zorder=2, ax=ax2)

        for _, row in avg_loc.iterrows():
            pitch_net.annotate(row['passer'], xy=(row['x'], row['y']), c='black',
                               va='center', ha='center', size=9, fontweight='bold', zorder=3, ax=ax2)

        sub_info = " (up to 1st sub)" if stop_at_sub else ""
        ax2.set_title(
            f"Pass Network - {pass_team} | Minutes {start_minute}-{end_minute}{sub_info} | Min. {min_passes} passes",
            color=text_color, fontsize=14, fontweight='bold', pad=12
        )
        st.pyplot(fig2)

# --- TAB 5: SHOTS TABLE ---
with tab5:
    st.subheader("Shot Details in Selected Range")
    display_df = shots.sort_values(by='shot_statsbomb_xg', ascending=False).copy()
    display_df['time'] = display_df.apply(lambda r: format_time(r['minute'], r['second']), axis=1)
    display_df['shot_statsbomb_xg'] = display_df['shot_statsbomb_xg'].round(3)
    cols = ['time', 'team', 'player', 'shot_statsbomb_xg', 'shot_outcome', 'shot_type']
    st.dataframe(display_df[cols], use_container_width=True, hide_index=True)

# --- TAB 6: AI BRIEFING ---
with tab6:
    st.subheader("Automated Statistical Analysis")
    st.markdown(
        f"Data range: **{minute_range[0]}' - {minute_range[1]}'** "
        f"(exclude penalties: **{'Yes' if exclude_penalties else 'No'}**, open play only: **{'Yes' if only_open_play else 'No'}**)."
    )

    def build_rich_match_summary(events_df, shots_df, h_team, a_team, m_range):
        min_start, min_end = m_range
        period_ev = events_df[
            (events_df['period'] < 5) &
            (events_df['minute'] >= min_start) &
            (events_df['minute'] <= min_end)
        ].copy()

        lines = [
            f"Match: {h_team} vs {a_team}",
            f"Analyzed interval: {min_start}' - {min_end}'",
            ""
        ]

        for team in [h_team, a_team]:
            t_ev = period_ev[period_ev['team'] == team]
            t_shots = shots_df[shots_df['team'] == team]

            total_shots = len(t_shots)
            total_xg = t_shots['shot_statsbomb_xg'].sum() if total_shots > 0 else 0.0
            avg_xg = (total_xg / total_shots) if total_shots > 0 else 0.0
            xg_non_pen = t_shots[t_shots['shot_type'] != 'Penalty']['shot_statsbomb_xg'].sum() if total_shots > 0 else 0.0

            goals = t_shots[t_shots['shot_outcome'] == 'Goal']
            on_target = t_shots[t_shots['shot_outcome'].isin(['Goal', 'Saved'])]
            blocked = t_shots[t_shots['shot_outcome'] == 'Blocked']
            in_box = t_shots[t_shots['x'] >= 102] if total_shots > 0 else pd.DataFrame()
            out_box = t_shots[t_shots['x'] < 102] if total_shots > 0 else pd.DataFrame()

            shot_types_str = ", ".join(
                [f"{k}: {v}" for k, v in t_shots['shot_type'].value_counts().items()]
            ) if total_shots > 0 else "none"

            t_passes = t_ev[t_ev['type'] == 'Pass'].copy()
            t_acc_passes = t_passes[t_passes['pass_outcome'].isna()]
            acc_pct = (len(t_acc_passes) / len(t_passes) * 100) if len(t_passes) > 0 else 0.0
            final_third_passes = 0
            left_pct = mid_pct = right_pct = 0.0
            if not t_passes.empty:
                t_passes['px'] = t_passes['location'].apply(lambda l: l[0] if isinstance(l, list) else np.nan)
                t_passes['py'] = t_passes['location'].apply(lambda l: l[1] if isinstance(l, list) else np.nan)
                final_third_passes = int((t_passes['px'] >= 80).sum())
                valid_y = t_passes['py'].dropna()
                if len(valid_y) > 0:
                    left_pct = (valid_y < 26.7).mean() * 100
                    mid_pct = ((valid_y >= 26.7) & (valid_y <= 53.3)).mean() * 100
                    right_pct = (valid_y > 53.3).mean() * 100

            pressures = int((t_ev['type'] == 'Pressure').sum())
            interceptions = int((t_ev['type'] == 'Interception').sum())
            recoveries = int((t_ev['type'] == 'Ball Recovery').sum())
            duels = int((t_ev['type'] == 'Duel').sum())
            dribbles = t_ev[t_ev['type'] == 'Dribble']
            dribbles_won = int((dribbles['dribble_outcome'] == 'Complete').sum()) if ('dribble_outcome' in dribbles.columns and not dribbles.empty) else 0
            fouls = int((t_ev['type'] == 'Foul Committed').sum())
            # Red cards extraction (direct Red Card and Second Yellow)
            red_cards_list = []
            for card_col in ['foul_committed_card', 'bad_behaviour_card']:
                if card_col in t_ev.columns:
                    rc_events = t_ev[t_ev[card_col].isin(['Red Card', 'Second Yellow'])].sort_values(['minute', 'second'])
                    for _, r in rc_events.iterrows():
                        player_name = r['player'] if pd.notna(r.get('player')) else "Unknown player"
                        red_cards_list.append(
                            f"{format_time(r['minute'], r['second'])} {player_name} ({r[card_col]})"
                        )
            red_cards_str = "; ".join(red_cards_list) if red_cards_list else "none"

            top_players = t_ev[t_ev['player'].notna()]['player'].value_counts().head(3)
            top_players_str = ", ".join([f"{name} ({cnt})" for name, cnt in top_players.items()]) if not top_players.empty else "none"

            key_shots = t_shots[
                (t_shots['shot_statsbomb_xg'] >= 0.15) | (t_shots['shot_outcome'] == 'Goal')
            ].sort_values(['minute', 'second'])
            key_shots_list = [
                f"{format_time(r['minute'], r['second'])} {r['player']} | type: {r['shot_type']} | xG: {r['shot_statsbomb_xg']:.2f} | outcome: {r['shot_outcome']}"
                for _, r in key_shots.iterrows()
            ]
            key_shots_str = "\n  * " + "\n  * ".join(key_shots_list) if key_shots_list else " none"

            lines.extend([
                f"=== {team} ===",
                f"- Shots: {total_shots} (on target: {len(on_target)}, goals: {len(goals)}, blocked: {len(blocked)})",
                f"- Shot locations: inside the box {len(in_box)}, outside the box {len(out_box)}",
                f"- Shot types: {shot_types_str}",
                f"- xG: {total_xg:.2f} (non-penalty: {xg_non_pen:.2f}, avg xG/shot: {avg_xg:.2f})",
                f"- Passes: {len(t_passes)} (accuracy: {acc_pct:.1f}%, final-third passes: {final_third_passes})",
                f"- Pass zones (width): left {left_pct:.0f}% / center {mid_pct:.0f}% / right {right_pct:.0f}%",
                f"- Pressing and defense: pressures {pressures}, interceptions {interceptions}, ball recoveries {recoveries}, duels {duels}, fouls {fouls}",
                f"- Red cards: {red_cards_str}",
                f"- Successful dribbles: {dribbles_won} / {len(dribbles)}",
                f"- Most active players (event count): {top_players_str}",
                f"- Key shots (goals or xG >= 0.15):{key_shots_str}",
                ""
            ])

        return "\n".join(lines)

    raw_stats_text = build_rich_match_summary(events, shots, home_team, away_team, minute_range)

    with st.expander("Preview raw statistics sent to AI"):
        st.code(raw_stats_text)

    api_key = st.secrets.get("GEMINI_API_KEY", "")
    if not api_key:
        api_key = st.text_input("Enter your Gemini API key (or store it in .streamlit/secrets.toml):", type="password")

    if st.button("Generate AI Insights", type="primary"):
        if not api_key:
            st.warning("Please provide an API key first to generate the analysis.")
        else:
            with st.spinner("Analyzing data..."):
                try:
                    client = genai.Client(api_key=api_key)

                    prompt = f"""
Based strictly on the match statistics provided below, produce a neutral, objective tactical analysis in English.
Do not invent facts not present in the data. Do not address a coach or assistant directly, do not suggest preparing video clips, and do not assume a specific moment of the match (e.g., half-time).

Requirements for the insights:
- Avoid obvious statements (do not merely repeat the final score or which team scored more goals).
- Highlight concrete imbalances: chance quality (average xG per shot, gap between open-play xG and penalties), threat location (inside vs. outside the box), build-up channels (pitch flanks), and pressing/off-ball effectiveness.
- Provide 4 to 5 concise, data-backed bullet points.
- If any red cards occurred, account for the timing and the impact of playing with a numerical disadvantage/advantage on passing, pressing, and chance creation.

Data:
{raw_stats_text}
"""
                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=prompt
                    )
                    st.success("Analysis ready.")
                    st.markdown(response.text)

                except Exception as e:
                    st.error(f"An error occurred while connecting to the AI API: {e}")