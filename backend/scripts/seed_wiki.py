import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.append(str(BASE_DIR))

from app.models import MeetingRecord  # noqa: E402
from app.services.wiki_store import WikiStore  # noqa: E402

random.seed(42)

store = WikiStore(BASE_DIR / "data" / "wiki")

REGIONS = ["North America", "EMEA", "APAC", "LATAM"]
CLIENTS = [
    "Atlas Retail",
    "Northwind Logistics",
    "BluePeak Energy",
    "Contoso Health",
    "Summit Finance",
    "Harbor Foods",
    "Crestview Telecom",
    "Evergreen Manufacturing",
    "Apex Airlines",
    "Solstice Pharma",
    "Nimbus Media",
    "Luna Hospitality",
    "Vertex Construction",
    "Pioneer Education",
    "Orchid Analytics",
    "Mariner Shipping",
    "Cascade Hardware",
    "Aspire Mobility",
    "Nova Public Sector",
    "Helios Security",
]

MARKET_INSIGHTS = [
    "Demand is shifting toward bundled services in Q3.",
    "Budget cycles are tightening, with CFOs requiring clearer ROI.",
    "New compliance rules are pushing clients to modernize reporting.",
    "There is strong interest in automation and self-serve analytics.",
]

COMPETITOR_NEWS = [
    "Competitor A launched an AI forecasting module.",
    "Competitor B is discounting heavily to win renewals.",
    "Client noted a pilot with Competitor C in APAC.",
    "No notable competitor updates.",
]

CHALLENGES = [
    "Data quality issues across regional teams.",
    "Slow onboarding for new client users.",
    "Limited visibility into pipeline performance.",
    "Integration gaps with CRM tools.",
]

OPPORTUNITIES = [
    "Expand analytics module to regional sales leaders.",
    "Pilot the premium support tier for enterprise teams.",
    "Bundle training services with the next renewal.",
    "Offer a dashboard redesign workshop.",
]

NEXT_STEPS = [
    "Schedule a technical deep dive next week.",
    "Share updated pricing proposal by Friday.",
    "Provide a demo focused on forecasting.",
    "Align on security requirements with IT.",
]

SENTIMENT = [
    "Positive and engaged.",
    "Cautiously optimistic.",
    "Neutral but needs proof of value.",
    "Concerned about timelines.",
]

INSIGHT_TOPICS = [
    "Enterprise analytics platforms",
    "Cloud cost-optimisation services",
    "AI-driven forecasting tooling",
    "Cybersecurity for distributed workforces",
    "Sustainable supply-chain technology",
    "Embedded payments infrastructure",
    "Healthcare data interoperability",
    "Industrial IoT and edge compute",
]

INSIGHT_TRENDS = [
    "Buyers are consolidating vendors and demanding multi-product bundles.",
    "Generative AI features have moved from nice-to-have to baseline expectation.",
    "Procurement cycles have lengthened by 20-30% on deals above $500K.",
    "Workloads are migrating from public cloud back to private/regional clouds for data residency.",
    "Analyst budgets are shifting from licences to managed-service engagements.",
    "Mid-market accounts are leap-frogging legacy on-prem tools entirely.",
]

INSIGHT_COMPETITION = [
    "Competitor A has acquired a niche AI player and re-priced their bundle aggressively.",
    "Two well-funded startups have entered the segment with usage-based pricing.",
    "Hyperscalers are bundling adjacent capabilities into their platforms at near-zero cost.",
    "An incumbent has lost two flagship logos this quarter, opening displacement plays.",
    "A regional player has expanded into our target territory with localised pricing.",
]

INSIGHT_REGULATORY = [
    "New data residency laws require regional data planes by end of next quarter.",
    "Updated AI governance guidance from regulators is increasing model-risk overhead.",
    "Carbon-disclosure mandates are pushing buyers to ask for ESG reporting features.",
    "Tightening export controls are shifting hardware sourcing strategies.",
    "No material regulatory change observed this period.",
]

INSIGHT_BUYER_PRIORITIES = [
    "Cost optimisation is the #1 priority; ROI must be provable inside 90 days.",
    "Security and compliance posture has overtaken speed-to-deploy.",
    "Buyers are prioritising platform consolidation to reduce vendor sprawl.",
    "Growth-stage buyers are favouring revenue-acceleration tooling over efficiency tooling.",
    "AI readiness and data foundations are the gating concern for senior buyers.",
]

INSIGHT_OPPORTUNITIES = [
    "Position the AI add-on as a wedge for net-new logos in regulated industries.",
    "Build a managed-services SKU to capture buyers shifting away from licences.",
    "Lead with platform-consolidation messaging in mid-market deals.",
    "Pursue displacement plays against the incumbent that lost two flagship logos.",
    "Bundle ESG reporting with the analytics module to win procurement-led deals.",
]

INSIGHT_ACTIONS = [
    "Brief the field on the new competitive bundle and update the battlecard by Friday.",
    "Pilot a managed-service offer with three lighthouse accounts this quarter.",
    "Co-author a point-of-view paper with marketing on AI governance.",
    "Run a workshop with product on regional data-plane requirements.",
    "Build an ROI calculator targeting CFO buyers and seed it through partners.",
]

INSIGHT_CONFIDENCE = [
    "High — corroborated across three independent customer conversations and analyst data.",
    "Medium — directional signal from two accounts, validating with broader sample.",
    "Medium — strong qualitative evidence but limited quantitative datapoints so far.",
    "High — aligned with analyst forecasts and observed in our pipeline mix.",
    "Low — early signal from a single account, monitoring for confirmation.",
]


def generate_meeting(client: str, region: str, date: datetime) -> MeetingRecord:
    return MeetingRecord(
        meeting_id=str(uuid4()),
        client_name=client,
        region=region,
        timestamp=date,
        record_type="client_meeting",
        answers={
            "region_info": f"{region} headquarters with distributed teams.",
            "meeting_objective": "Review quarterly performance and align on next steps.",
            "market_insights": random.choice(MARKET_INSIGHTS),
            "competitor_news": random.choice(COMPETITOR_NEWS),
            "challenges": random.choice(CHALLENGES),
            "opportunities": random.choice(OPPORTUNITIES),
            "next_steps": random.choice(NEXT_STEPS),
            "sentiment": random.choice(SENTIMENT),
        },
    )


def generate_insight(client: str, region: str, date: datetime) -> MeetingRecord:
    topic = random.choice(INSIGHT_TOPICS)
    return MeetingRecord(
        meeting_id=str(uuid4()),
        client_name=client,
        region=region,
        timestamp=date,
        record_type="market_insight",
        answers={
            "region_info": f"{region} — multi-country footprint with regional buying centres.",
            "topic_area": topic,
            "key_trends": random.choice(INSIGHT_TRENDS),
            "competitive_landscape": random.choice(INSIGHT_COMPETITION),
            "regulatory_signals": random.choice(INSIGHT_REGULATORY),
            "buyer_priorities": random.choice(INSIGHT_BUYER_PRIORITIES),
            "opportunity_implications": random.choice(INSIGHT_OPPORTUNITIES),
            "recommended_action": random.choice(INSIGHT_ACTIONS),
            "confidence_level": random.choice(INSIGHT_CONFIDENCE),
        },
    )


INSIGHT_SUMMARY_TEMPLATE = """# Market Insight: {client}

**Region**: {region}
**Date**: {date}
**Topic**: {topic}

## Insight Snapshot
A concise field-intelligence note covering **{topic}** in {region}, capturing what is changing in the market and the implications for our team.

## Key Trends
- {trends}

## Competitive Landscape
- {competition}

## Regulatory & Risk Signals
- {regulatory}

## Buyer Priorities
- {buyer}

## Opportunities & Recommended Actions
- {opportunity}
- {action}

## Confidence Assessment
{confidence}
"""


MEETING_SUMMARY_TEMPLATE = """# Meeting Summary: {client}

**Region**: {region}
**Date**: {date}

## Meeting Objective
Review quarterly performance and align on next steps.

## Market Insights & Competitor News
{market}

{competitor}

## Challenges
{challenges}

## Opportunities
{opportunities}

## Next Steps
{next_steps}

## Client Sentiment
{sentiment}
"""


def render_meeting_summary(meeting: MeetingRecord) -> str:
    answers = meeting.answers
    return MEETING_SUMMARY_TEMPLATE.format(
        client=meeting.client_name,
        region=meeting.region,
        date=meeting.timestamp.isoformat(),
        market=answers.get("market_insights", ""),
        competitor=answers.get("competitor_news", ""),
        challenges=answers.get("challenges", ""),
        opportunities=answers.get("opportunities", ""),
        next_steps=answers.get("next_steps", ""),
        sentiment=answers.get("sentiment", ""),
    )


def render_insight_summary(meeting: MeetingRecord) -> str:
    answers = meeting.answers
    return INSIGHT_SUMMARY_TEMPLATE.format(
        client=meeting.client_name,
        region=meeting.region,
        date=meeting.timestamp.isoformat(),
        topic=answers.get("topic_area", "Market dynamics"),
        trends=answers.get("key_trends", ""),
        competition=answers.get("competitive_landscape", ""),
        regulatory=answers.get("regulatory_signals", ""),
        buyer=answers.get("buyer_priorities", ""),
        opportunity=answers.get("opportunity_implications", ""),
        action=answers.get("recommended_action", ""),
        confidence=answers.get("confidence_level", ""),
    )


def main() -> None:
    total_meetings = 100
    total_insights = 30
    start_date = datetime.now(timezone.utc) - timedelta(days=90)

    for i in range(total_meetings):
        client = CLIENTS[i % len(CLIENTS)]
        region = random.choice(REGIONS)
        date = start_date + timedelta(days=random.randint(0, 90))
        meeting = generate_meeting(client, region, date)
        store.save_meeting(meeting, summary_text=render_meeting_summary(meeting))

    for i in range(total_insights):
        client = CLIENTS[i % len(CLIENTS)]
        region = random.choice(REGIONS)
        date = start_date + timedelta(days=random.randint(0, 90))
        insight = generate_insight(client, region, date)
        store.save_meeting(insight, summary_text=render_insight_summary(insight))


if __name__ == "__main__":
    main()
