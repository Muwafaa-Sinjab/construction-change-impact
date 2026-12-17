import plotly.graph_objects as go


def resource_loading_figure(loading, snapshot):
    """
    Create a resource loading chart.

    Shows daily resource demand and resource availability.
    """

    fig = go.Figure()

    daily = loading["daily"]

    # Add one demand line for each resource.
    for resource in snapshot["resources"]:

        resource_id = resource["id"]
        resource_name = resource["name"]
        available = resource["available_per_day"]

        demand = daily[resource_id]
        days = list(range(len(demand)))

        # Resource demand line.
        fig.add_trace(
            go.Scatter(
                x=days,
                y=demand,
                mode="lines",
                name=f"{resource_name} - Demand",
                hovertemplate=(
                    "Day: %{x}<br>"
                    "Demand: %{y}<extra></extra>"
                )
            )
        )

        # Resource availability line.
        fig.add_trace(
            go.Scatter(
                x=days,
                y=[available] * len(days),
                mode="lines",
                line=dict(dash="dash"),
                name=f"{resource_name} - Available",
                hovertemplate=(
                    "Day: %{x}<br>"
                    "Available: %{y}<extra></extra>"
                )
            )
        )

    # Chart layout.
    fig.update_layout(
        title="Daily Resource Loading",
        xaxis_title="Project Day",
        yaxis_title="Resource Units",
        hovermode="x unified",
        template="plotly_white",
        legend_title="Resources",
        height=650
    )

    return fig




CRITICAL_COLOR = "#d62728"      # Red for critical-path activities
NON_CRITICAL_COLOR = "#4c78a8"  # Neutral blue for non-critical activities
def gantt_figure(snapshot, schedule):
    """
    Create a read-only Gantt chart of the project schedule.

    Displays one horizontal bar per activity from ES to EF in project days,
    highlights critical-path activities in red, and draws a vertical dashed
    line at finish_day. Does not modify snapshot or schedule.
    """
    sched_activities = schedule["activities"]
    finish_day = schedule["finish_day"]

    # Build separate lists without touching snapshot or schedule.
    y_labels = []
    starts = []
    durations = []
    colors = []
    hover_texts = []

    for act in snapshot["activities"]:
        aid = act["id"]
        name = act["name"]
        info = sched_activities[aid]

        es = info["es"]
        ef = info["ef"]
        duration = ef - es
        slack = info["slack"]
        is_critical = bool(info["critical"])

        label = f"{aid} – {name}"
        y_labels.append(label)
        starts.append(es)
        durations.append(duration)
        colors.append(CRITICAL_COLOR if is_critical else NON_CRITICAL_COLOR)
        hover_texts.append(
            f"<b>{label}</b><br>"
            f"ES: day {es}<br>"
            f"EF: day {ef}<br>"
            f"Duration: {duration} days<br>"
            f"Slack: {slack} days"
        )

    fig = go.Figure()

    # Main horizontal bar trace: starts at ES, length is EF - ES.
    fig.add_trace(
        go.Bar(
            y=y_labels,
            x=durations,
            base=starts,
            orientation="h",
            marker=dict(color=colors),
            hovertext=hover_texts,
            hovertemplate="%{hovertext}<extra></extra>",
            showlegend=False,
        )
    )

    # Legend-only markers so users can immediately see what the colors mean.
    fig.add_trace(
        go.Scatter(
            x=[None],
            y=[None],
            mode="markers",
            marker=dict(symbol="square", size=12, color=CRITICAL_COLOR),
            name="Critical path",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[None],
            y=[None],
            mode="markers",
            marker=dict(symbol="square", size=12, color=NON_CRITICAL_COLOR),
            name="Non-critical",
        )
    )

    # Vertical dashed line at the real finish_day from schedule.
    fig.add_vline(
        x=finish_day,
        line_dash="dash",
        line_color="black",
        line_width=2,
        annotation_text=f"Finish: day {finish_day}",
        annotation_position="top left",
    )

    # Keep A1 at the top and scale chart height to fit all activities cleanly.
    fig.update_layout(
        title="Project Schedule (Gantt)",
        xaxis=dict(title="Project day", rangemode="tozero"),
        yaxis=dict(
            autorange="reversed",
            categoryorder="array",
            categoryarray=y_labels,
        ),
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=max(450, 32 * len(y_labels) + 120),
    )

    return fig