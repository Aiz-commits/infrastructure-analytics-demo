---
title: "AI Controller — Business Plan"
subtitle: "Faster, safer checking of public-works payment statements (décomptes) in Morocco"
author: "Ilyass Aizzi · BBA student, Al Akhawayn University · Data & Finance Intern, Excelium"
date: "December 2026 · Student project · All product data shown is synthetic"
---

# 1. Summary

Every month, on every public-works site in Morocco, a contractor sends a **décompte**: a payment statement
listing the work done and the amount owed. Before it is paid, someone at the public owner or the engineering
office (BET) must check it by hand: the arithmetic, retention, VAT, the link with last month, the prices against
the contract, and whether the work really exists on site. It is slow, repetitive and easy to get wrong.

**AI Controller** reads a décompte (Excel, PDF or photo), runs every check in **Python**, and gives the
controller a clear answer in seconds: what is OK, what needs review, and why, with the exact cell or line. The AI
only reads and writes text; **it never computes money**, and **a human always approves**. A working demo is
live today: <https://infrastructure-analytics-demo-4mfqpmmrpqmf9hamcevdrf.streamlit.app/>.

The market is growing fast: Morocco plans **380 billion dirhams** of public investment in 2026, up 12 % from
2025 [1]. **Our ask is a pilot**, not money: one public owner or engineering office to test AI Controller on
real décomptes for three months.

# 2. The problem

- **Manual checking does not scale.** One décompte has dozens of numbers and contract lines. Public investment
  rises every year [1], but control teams do not grow as fast.
- **Mistakes cost money and time.** An error in VAT, retention or a unit price is paid unless someone catches it.
  A statement sent back for correction delays payment.
- **Late payment hurts contractors.** The construction sector (BTP) alone accounts for about 21 % of supplier
  complaints received by Morocco's Payment Delays Observatory [3]. A private study of 25,000+ companies reports an
  average customer payment delay of 211 days in BTP in 2024 [4]. Faster, cleaner checking helps both sides.
- **Paper says nothing about the site.** A statement can be perfectly calculated and still bill work that is
  not built yet.

# 3. The solution

AI Controller was built in six phases. Each one is working in the public demo with synthetic data.

| Phase | What it does |
|---|---|
| 1. Controller | Reads a décompte, checks retention, net, VAT, TTC, cumulative totals and continuity with last month. Writes a French memo and a contractor email. Human approves. |
| 1.5. Memory | Decisions on the bundled examples are saved (SQL database) and shown as a public history. |
| 2. PDF & photo reading | Reads scanned PDFs and phone photos with AI; the user confirms every value before checks run. |
| 2.5. Dashboard | Power BI management report across a synthetic portfolio of projects. |
| 3. Automation | A décompte sent by email is checked automatically; the controller gets a phone alert and approves with a PIN. |
| 4. Price list (BPU) | Each line is checked against the contract's unit-price list and contract quantities. |
| 5. Billed vs built | Site photos are compared with billed quantities; big gaps become "check this zone", never proof. |
| 6. Portfolio & Risk | Compares prices across projects and gives each contractor a 0–100 risk score with clear reasons. |

![The Checks list: every rule, its status, the difference in DH and the exact cells (synthetic example).](img/controller_result.png)

**How it stays safe.** Python computes every amount with exact decimals. The AI's text is checked against the
Python numbers before it is shown. Photo and risk findings are hints for the controller, never accusations.
Nothing is paid or sent without a human decision.

![Phase 6: one view of contractor risk across many projects (synthetic, fictional companies).](img/portfolio_risk.png)

In the synthetic portfolio, the Portfolio & Risk page shows, for example, that one fictional contractor scores
**75/100 (High)**: 4 of its 6 statements had errors needing review and 2 of its 8 prices are more than 10 % above
the median across projects (manholes +22 %, kerbs +12 %). That tells a manager where to look first.

# 4. Market

- **Public investment:** 380 billion DH planned for 2026 (340 billion in 2025), of which 179.7 billion through
  public companies and institutions (EEP) and 22.5 billion through local authorities [1][2].
- **Sector weight:** construction and public works represent about 6 % of GDP and employ more than one million
  people [5].
- **Who checks décomptes:** the State, regions and municipalities, public companies (water, energy, transport,
  housing), and the engineering offices that supervise works for them. Every active public-works contract
  produces roughly one décompte per month.

We do not yet have a reliable count of active contracts; the sizing below is an **assumption** (see the
Assumptions table) to be tested during the pilot.

# 5. Customers

1. **Engineering offices (BET) and project-management firms** — they check décomptes for many owners; time saved
   is their margin. *First target: fastest to decide, closest to the work.*
2. **Public owners and public companies** — they want fewer errors, a clear audit trail and on-time payment.
3. **Large contractors** — they can check their own statements before sending them, to be paid faster.

# 6. Business model and pricing

- **Subscription per active project per month** (assumption: **1,500 DH HT**, see A3). One price, easy to
  budget, grows with the client's portfolio. The value is mostly in **errors caught before payment**, a clean
  audit trail and faster approval — the hours saved (A2) are a bonus, not the reason to buy.
- **Portfolio & Risk dashboard** included from 10 active projects.
- **Pilot:** 3 months free for one partner, in exchange for feedback and a reference.
- Public buyers purchase through public procurement; the first sales go to engineering offices and private
  contractors, which can buy directly.

# 7. Competition

| Option | Strength | Gap |
|---|---|---|
| Manual checking in Excel | Free, familiar | Slow, error-prone, no audit trail |
| General construction platforms (e.g. Procore, Autodesk Construction Cloud, Oracle Aconex) | Full project management | Not built for Moroccan décomptes, retention/VAT rules or BPU checks; heavy to deploy |
| Local accounting / ERP software | Already in finance teams | Records payments; does not check the statement against the contract or the site |
| **AI Controller** | Built for the Moroccan décompte: rules, BPU, site photos, French memo, human approval | New; needs a first real reference (the pilot) |

# 8. Costs and 3-year scenario

This is an **illustrative scenario**, not a forecast. Every input is in the Assumptions table.

| | Year 1 | Year 2 | Year 3 |
|---|---|---|---|
| Average paying projects (A4) | 4 (6 months) | 20 | 70 |
| Revenue (DH HT) | 36,000 | 360,000 | 1,260,000 |
| Hosting, database, AI usage (A5) | 30,000 | 60,000 | 120,000 |
| Team (A6) | 0 (founder, part-time) | 240,000 | 600,000 |
| **Result before tax** | **6,000** | **60,000** | **540,000** |

**Assumptions**

| # | Assumption | Value | Why / how to test |
|---|---|---|---|
| A1 | Décomptes per active project | 1 per month | Usual monthly billing; confirm in pilot |
| A2 | Time saved per décompte | 1–2 hours | Our estimate from building the checks; measure in pilot |
| A3 | Price | 1,500 DH HT / project / month | Value is mainly errors caught, not hours: in the synthetic D5 example, the four items needing review add up to 35,800 DH of differences in one statement. Catching one real error of this size (~35,800 DH) is worth about two years of subscription (18,000 DH a year). Test willingness to pay in the pilot |
| A4 | Paying projects | 4 → 20 → 70 | 1 pilot, then 2–3 clients a year |
| A5 | Running costs | 2,500 → 5,000 → 10,000 DH / month | Current demo runs on free tiers; AI cost per décompte is small |
| A6 | Team | founder → 1 developer → 2 people + sales | Hire only after paying clients |

# 9. Risks and how we handle them

| Risk | Answer |
|---|---|
| The AI reads a number wrong | Python checks every number; the user confirms AI-read values; a human approves |
| Confidential project data | Synthetic data in the demo; for clients: private deployment, no data used for training, access control |
| Slow adoption by public buyers | Start with engineering offices and contractors; use the pilot as a reference |
| Rules differ between contracts | Rules (VAT, retention, tolerance) are settings, not code |
| A risk score is unfair to a contractor | Transparent formula, reasons in plain words, never sent to the contractor, "where to look first" only |

# 10. Team and next steps

**Ilyass Aizzi** — BBA student at Al Akhawayn University (FinTech, Business Analytics & AI), Data & Finance
Intern at Excelium (internship host; this demo uses synthetic data only). Designed and built AI Controller end
to end: Python checks, AI reading, automation, dashboard.

**Next 6 months**

1. Find one pilot partner (engineering office or public owner) — **this is our ask.**
2. Run the pilot for 3 months on real décomptes, privately; measure time saved (A2) and errors caught.
3. Turn the pilot into a reference and a first paid contract.

**Contact:** LinkedIn <https://www.linkedin.com/in/ilyass-aizzi/> · Live demo
<https://infrastructure-analytics-demo-4mfqpmmrpqmf9hamcevdrf.streamlit.app/>

# Sources

All accessed 10 December 2026.

1. Le360, "Budget: un investissement public record de 380 milliards de dirhams en 2026".
   <https://fr.le360.ma/economie/budget-un-investissement-public-record-de-380-milliards-de-dirhams-en-2026_QPFF2DUODRGNJLIRKXUMXHYSRE/>
2. Finances News Hebdo, "Investissements publics en 2026 : 380 MMDH…".
   <https://fnh.ma/article/actualites-marocaines/investissements-publics-maroc-croissance-2026>
3. TelQuel, "Observatoire des délais de paiement : le secteur du BTP concentre 21 % des réclamations des
   fournisseurs" (26 July 2024). <https://telquel.ma/instant-t/2024/07/26/observatoire-des-delais-de-paiement-le-secteur-du-btp-concentre-21-des-reclamations-des-fournisseurs_1885968/>
4. Hespress, "Délais de paiement : la réforme réduit les délais, pas encore l'asymétrie" (Inforisk study).
   <https://fr.hespress.com/490533-delais-de-paiement-la-reforme-reduit-les-delais-pas-encore-lasymetrie.html>
5. Médias24, "BTP marocain : un marché qui a changé d'échelle…" (23 November 2025).
   <https://medias24.com/2025/11/23/btp-marocain-un-marche-qui-a-change-dechelle-sous-leffet-des-investissements-publics-et-prives-1582113/>
6. Ministry of Economy and Finance, Observatoire des Délais de Paiement.
   <https://www.finances.gov.ma/fr/Pages/observatoire-delais-paiement.aspx>
