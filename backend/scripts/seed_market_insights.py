"""Seed synthetic market-insight records into the existing wiki.

Run from the backend folder:

    python scripts/seed_market_insights.py
"""
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.append(str(BASE_DIR))

from app.models import MeetingRecord  # noqa: E402
from app.services.wiki_store import WikiStore  # noqa: E402

random.seed(7)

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

INSIGHT_TOPICS = [
    "Enterprise analytics platforms",
    "Cloud cost-optimisation services",
    "AI-driven forecasting tooling",
    "Cybersecurity for distributed workforces",
    "Sustainable supply-chain technology",
    "Embedded payments infrastructure",
    "Healthcare data interoperability",
    "Industrial IoT and edge compute",
    "Generative AI for customer service",
    "Vertical SaaS for regulated industries",
]

INSIGHT_TRENDS = [
    "Buyers are consolidating vendors and demanding multi-product bundles to reduce sprawl.",
    "Generative AI features have moved from a nice-to-have to a baseline expectation in RFPs.",
    "Procurement cycles have lengthened by 20-30% on deals above $500K, with more stakeholder approvals required.",
    "Workloads are migrating from public cloud back to private and regional clouds for data residency.",
    "Analyst budgets are shifting from licences to managed-service engagements with bundled outcomes.",
    "Mid-market accounts are leap-frogging legacy on-prem tools entirely and going cloud-native.",
    "Deal scrutiny on TCO and payback period has intensified — finance teams now sit on every steerco.",
]

INSIGHT_COMPETITION = [
    "Competitor A has acquired a niche AI player and re-priced their bundle aggressively below market.",
    "Two well-funded startups have entered the segment with usage-based pricing and aggressive land-and-expand.",
    "Hyperscalers are bundling adjacent capabilities into their platforms at near-zero incremental cost.",
    "An incumbent has lost two flagship logos this quarter, opening clear displacement plays.",
    "A regional player has expanded into our target territory with localised pricing and language support.",
    "Open-source alternative is gaining traction with engineering-led buyers; commercial layer still immature.",
]

INSIGHT_REGULATORY = [
    "New data residency laws require regional data planes by end of next quarter.",
    "Updated AI governance guidance from regulators is increasing model-risk overhead for buyers.",
    "Carbon-disclosure mandates are pushing buyers to ask for ESG reporting features in core workflows.",
    "Tightening export controls are shifting hardware sourcing strategies and lengthening procurement.",
    "Sector-specific compliance regime (HIPAA / PCI / GDPR uplift) is gating buying decisions.",
    "No material regulatory change observed this period — environment remains stable.",
]

INSIGHT_BUYER_PRIORITIES = [
    "Cost optimisation is the #1 priority; ROI must be provable inside 90 days for new spend.",
    "Security and compliance posture has overtaken speed-to-deploy as the gating criterion.",
    "Buyers are prioritising platform consolidation to reduce vendor sprawl and contract overhead.",
    "Growth-stage buyers are favouring revenue-acceleration tooling over efficiency tooling this cycle.",
    "AI readiness and data foundations are the headline concern for senior buyers and boards.",
    "Buyers are demanding flexible commercial terms — usage-based, ramped, or outcome-based pricing.",
]

INSIGHT_OPPORTUNITIES = [
    "Position the AI add-on as a wedge for net-new logos in regulated industries.",
    "Build a managed-services SKU to capture buyers shifting away from licence-only models.",
    "Lead with platform-consolidation messaging in mid-market deals and quantify vendor savings.",
    "Pursue displacement plays against the incumbent that lost two flagship logos this quarter.",
    "Bundle ESG reporting with the analytics module to win procurement-led, board-mandated deals.",
    "Develop a fast-start pilot package targeting CFO buyers with a guaranteed 90-day ROI.",
]

INSIGHT_ACTIONS = [
    "Brief the field on the new competitive bundle and update the battlecard by Friday.",
    "Pilot a managed-service offer with three lighthouse accounts this quarter.",
    "Co-author a point-of-view paper with marketing on AI governance for regulated industries.",
    "Run a workshop with product on regional data-plane requirements for APAC and EMEA.",
    "Build an ROI calculator targeting CFO buyers and seed it through the partner channel.",
    "Schedule executive briefings with the top 10 displacement targets in the next 30 days.",
]

INSIGHT_CONFIDENCE = [
    "High — corroborated across three independent customer conversations and analyst data.",
    "Medium — directional signal from two accounts; validating with a broader sample next quarter.",
    "Medium — strong qualitative evidence but limited quantitative datapoints so far.",
    "High — aligned with analyst forecasts and clearly observed in our own pipeline mix.",
    "Low — early signal from a single account; monitoring for confirmation over the next 30 days.",
]

INSIGHT_SUMMARY_TEMPLATE = """# Market Insight: {client}

**Region**: {region}
**Date**: {date}
**Topic**: {topic}

## Insight Snapshot
A field-intelligence note covering **{topic}** in **{region}**, capturing what is changing in the market and the practical implications for our team and pipeline.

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


def generate_insight(client: str, region: str, date: datetime) -> MeetingRecord:
    return MeetingRecord(
        meeting_id=str(uuid4()),
        client_name=client,
        region=region,
        timestamp=date,
        record_type="market_insight",
        answers={
            "region_info": f"{region} — multi-country footprint with regional buying centres.",
            "topic_area": random.choice(INSIGHT_TOPICS),
            "key_trends": random.choice(INSIGHT_TRENDS),
            "competitive_landscape": random.choice(INSIGHT_COMPETITION),
            "regulatory_signals": random.choice(INSIGHT_REGULATORY),
            "buyer_priorities": random.choice(INSIGHT_BUYER_PRIORITIES),
            "opportunity_implications": random.choice(INSIGHT_OPPORTUNITIES),
            "recommended_action": random.choice(INSIGHT_ACTIONS),
            "confidence_level": random.choice(INSIGHT_CONFIDENCE),
        },
    )


def main(total_insights: int = 30) -> None:
    start_date = datetime.utcnow() - timedelta(days=90)
    for i in range(total_insights):
        client = CLIENTS[i % len(CLIENTS)]
        region = random.choice(REGIONS)
        date = start_date + timedelta(days=random.randint(0, 90))
        insight = generate_insight(client, region, date)
        store.save_meeting(insight, summary_text=render_insight_summary(insight))
    print(f"Seeded {total_insights} synthetic market-insight records.")


if __name__ == "__main__":
    main()
