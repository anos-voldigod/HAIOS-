"""
HAIOS – Charts Module
All Plotly visualisations used on the dashboard.
Dark terminal aesthetic to match the OS theme.
"""

import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from typing import Optional

# ─── Theme Tokens ─────────────────────────────────────────────────────────────

BG_COLOR    = "#090d16"
PAPER_BG    = "#101520"
GRID_COLOR  = "#21262d"
FONT_COLOR  = "#e6edf3"
FONT_FAMILY = "Inter, sans-serif"

ACCENT_GREEN  = "#3fb950"  # Muted Emerald Green
ACCENT_BLUE   = "#58a6ff"  # Muted Ice Blue
ACCENT_YELLOW = "#f0883e"  # Muted Soft Amber
ACCENT_RED    = "#f85149"  # Muted Soft Crimson
ACCENT_PURPLE = "#bc8cff"  # Muted Soft Lavender

METRIC_COLORS = {
    "cpu_usage":     ACCENT_BLUE,
    "ram_usage":     ACCENT_GREEN,
    "burnout_risk":  ACCENT_RED,
    "system_health": ACCENT_YELLOW,
}

_BASE_LAYOUT = dict(
    paper_bgcolor=PAPER_BG,
    plot_bgcolor=BG_COLOR,
    font=dict(family=FONT_FAMILY, color=FONT_COLOR, size=11),
    margin=dict(l=50, r=20, t=40, b=40),
    xaxis=dict(
        gridcolor=GRID_COLOR,
        linecolor=GRID_COLOR,
        showgrid=True,
        zeroline=False,
    ),
    yaxis=dict(
        gridcolor=GRID_COLOR,
        linecolor=GRID_COLOR,
        showgrid=True,
        zeroline=False,
        range=[0, 105],
    ),
    legend=dict(
        bgcolor="rgba(0,0,0,0)",
        bordercolor=GRID_COLOR,
        font=dict(size=10),
    ),
    hoverlabel=dict(
        bgcolor=PAPER_BG,
        font_size=11,
        font_family=FONT_FAMILY,
    ),
)


def _base_layout(**overrides) -> dict:
    layout = dict(_BASE_LAYOUT)
    layout.update(overrides)
    return layout


# ─── Gauge Chart ─────────────────────────────────────────────────────────────

def gauge_chart(
    value: float,
    title: str,
    color: str,
    invert: bool = False,
) -> go.Figure:
    """
    Circular gauge for a single 0-100 metric.
    `invert=True` means high value = red (e.g. burnout risk).
    """
    # Determine indicator color based on value
    if invert:
        if value >= 80:
            bar_color = ACCENT_RED
        elif value >= 60:
            bar_color = ACCENT_RED
        elif value >= 40:
            bar_color = ACCENT_YELLOW
        else:
            bar_color = color
    else:
        if value <= 20:
            bar_color = ACCENT_RED
        elif value <= 40:
            bar_color = ACCENT_RED
        elif value <= 60:
            bar_color = ACCENT_YELLOW
        else:
            bar_color = color

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=value,
            title=dict(text=title, font=dict(size=12, color=FONT_COLOR, family=FONT_FAMILY)),
            number=dict(
                suffix="%",
                font=dict(size=22, color=bar_color, family=FONT_FAMILY),
            ),
            gauge=dict(
                axis=dict(
                    range=[0, 100],
                    tickwidth=1,
                    tickcolor=GRID_COLOR,
                    tickfont=dict(size=9, color=FONT_COLOR),
                    nticks=6,
                ),
                bar=dict(color=bar_color, thickness=0.25),
                bgcolor=BG_COLOR,
                borderwidth=1,
                bordercolor=GRID_COLOR,
                steps=[
                    dict(range=[0, 40],  color="#102517"),
                    dict(range=[40, 70], color="#252010"),
                    dict(range=[70, 100], color="#301515"),
                ],
                threshold=dict(
                    line=dict(color=bar_color, width=2),
                    thickness=0.8,
                    value=value,
                ),
            ),
        )
    )
    fig.update_layout(
        paper_bgcolor=PAPER_BG,
        font=dict(family=FONT_FAMILY, color=FONT_COLOR),
        height=200,
        margin=dict(l=20, r=20, t=30, b=10),
    )
    return fig


# ─── History Line Chart ───────────────────────────────────────────────────────

def history_chart(history_df: pd.DataFrame) -> go.Figure:
    """
    Multi-line chart of all 4 metrics over time.
    """
    if history_df.empty:
        fig = go.Figure()
        fig.update_layout(
            **_base_layout(title="No history yet — add tasks and journal entries to begin tracking."),
            height=300,
        )
        return fig

    fig = go.Figure()

    metric_labels = {
        "cpu_usage":     ("CPU Usage",    ACCENT_BLUE),
        "ram_usage":     ("RAM Usage",    ACCENT_GREEN),
        "burnout_risk":  ("Burnout Risk", ACCENT_RED),
        "system_health": ("Sys Health",   ACCENT_YELLOW),
    }

    for col, (label, color) in metric_labels.items():
        if col not in history_df.columns:
            continue
        fig.add_trace(
            go.Scatter(
                x=history_df["timestamp"],
                y=history_df[col],
                name=label,
                mode="lines+markers",
                line=dict(color=color, width=2),
                marker=dict(size=4, color=color),
                hovertemplate=f"<b>{label}</b>: %{{y:.1f}}%<br>%{{x}}<extra></extra>",
            )
        )

    fig.update_layout(
        **_base_layout(
            title=dict(text="System Metrics History", font=dict(size=13, color=FONT_COLOR)),
            xaxis=dict(
                gridcolor=GRID_COLOR,
                linecolor=GRID_COLOR,
                showgrid=True,
                zeroline=False,
                tickangle=-30,
                tickfont=dict(size=9),
            ),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                bgcolor="rgba(0,0,0,0)",
            ),
        ),
        height=320,
    )
    return fig


# ─── Attention Bar Chart ──────────────────────────────────────────────────────

def attention_bar_chart(consumers: list[dict]) -> go.Figure:
    """
    Horizontal bar chart of top attention consumers.
    """
    if not consumers:
        fig = go.Figure()
        fig.update_layout(
            **_base_layout(title="No active tasks"),
            height=220,
        )
        return fig

    labels = [c["title"][:30] + "…" if len(c["title"]) > 30 else c["title"] for c in consumers]
    values = [c["percentage"] for c in consumers]
    pris   = [c["priority"] for c in consumers]

    # Color by priority
    pri_color = {
        "Critical": ACCENT_RED,
        "High":     ACCENT_RED,
        "Medium":   ACCENT_BLUE,
        "Low":      ACCENT_GREEN,
    }
    colors = [pri_color.get(p, ACCENT_BLUE) for p in pris]

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker=dict(color=colors, line=dict(color=GRID_COLOR, width=0.5)),
            text=[f"{v}%" for v in values],
            textposition="outside",
            textfont=dict(size=10, color=FONT_COLOR),
            hovertemplate="<b>%{y}</b><br>Attention: %{x:.1f}%<extra></extra>",
        )
    )
    fig.update_layout(
        **_base_layout(
            title=dict(text="Top Attention Consumers", font=dict(size=13, color=FONT_COLOR)),
            yaxis=dict(
                gridcolor=GRID_COLOR,
                linecolor=GRID_COLOR,
                autorange="reversed",
                tickfont=dict(size=10),
            ),
            xaxis=dict(
                gridcolor=GRID_COLOR,
                linecolor=GRID_COLOR,
                range=[0, max(values) * 1.3 if values else 100],
                ticksuffix="%",
            ),
        ),
        height=max(220, 40 * len(consumers)),
    )
    return fig


# ─── Memory Leak Bar Chart ────────────────────────────────────────────────────

def memory_leak_chart(leaks: list[dict]) -> go.Figure:
    """Bar chart of repeated journal phrases."""
    if not leaks:
        fig = go.Figure()
        fig.update_layout(
            **_base_layout(title="No memory leaks detected"),
            height=200,
        )
        return fig

    phrases   = [l["phrase"][:40] for l in leaks]
    freqs     = [l["frequency"] for l in leaks]

    fig = go.Figure(
        go.Bar(
            x=freqs,
            y=phrases,
            orientation="h",
            marker=dict(
                color=ACCENT_PURPLE,
                line=dict(color=GRID_COLOR, width=0.5),
            ),
            text=[f"×{f}" for f in freqs],
            textposition="outside",
            textfont=dict(size=10, color=FONT_COLOR),
            hovertemplate="<b>%{y}</b><br>Occurrences: %{x}<extra></extra>",
        )
    )
    fig.update_layout(
        **_base_layout(
            title=dict(text="Memory Leaks — Repeated Concerns", font=dict(size=13, color=FONT_COLOR)),
            yaxis=dict(
                gridcolor=GRID_COLOR,
                linecolor=GRID_COLOR,
                autorange="reversed",
                tickfont=dict(size=10),
            ),
            xaxis=dict(
                gridcolor=GRID_COLOR,
                linecolor=GRID_COLOR,
                tickformat="d",
                title="Occurrences",
            ),
        ),
        height=max(200, 36 * len(leaks)),
    )
    return fig


# ─── CPU vs RAM Scatter ───────────────────────────────────────────────────────

def cpu_ram_scatter(history_df: pd.DataFrame) -> go.Figure:
    """Scatter of CPU vs RAM to reveal correlation patterns."""
    if history_df.empty or len(history_df) < 2:
        fig = go.Figure()
        fig.update_layout(**_base_layout(title="Not enough data yet"), height=250)
        return fig

    fig = go.Figure(
        go.Scatter(
            x=history_df["cpu_usage"],
            y=history_df["ram_usage"],
            mode="markers+lines",
            marker=dict(
                color=history_df.index,
                colorscale=[[0, ACCENT_BLUE], [1, ACCENT_RED]],
                size=8,
                line=dict(color=GRID_COLOR, width=0.5),
                showscale=False,
            ),
            line=dict(color=GRID_COLOR, width=0.5, dash="dot"),
            hovertemplate="CPU: %{x:.1f}%<br>RAM: %{y:.1f}%<extra></extra>",
        )
    )
    fig.update_layout(
        **_base_layout(
            title=dict(text="CPU vs RAM Correlation", font=dict(size=13, color=FONT_COLOR)),
            xaxis=dict(
                gridcolor=GRID_COLOR,
                linecolor=GRID_COLOR,
                title="CPU Usage (%)",
                range=[0, 105],
            ),
            yaxis=dict(
                gridcolor=GRID_COLOR,
                linecolor=GRID_COLOR,
                title="RAM Usage (%)",
                range=[0, 105],
            ),
        ),
        height=280,
    )
    return fig
