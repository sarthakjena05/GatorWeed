# GatorWeed evaluation (2026-12-02T19:02:14)

Commit `44f97e9`, Python 3.12.6, Windows-11-10.0.26300-SP0. Each scenario was repeated 50 times; times are wall-clock per full scenario.

## Part A: rule-engine scenarios (photo stage uses injected facts, no image processing)

**23/23 scenarios passed.**

| ID | Category | Scenario | Expected | Actual | Rules fired | Top CFs | Follow-ups | Median ms | Pass |
|----|----------|----------|----------|--------|-------------|---------|-----------|-----------|------|
| S1 | species | Crabgrass from checklist (R4) | identified / crabgrass | identified / crabgrass | R4 -> R12 | crabgrass 0.950, dollarweed 0.000 | - | 0.069 | PASS |
| S2 | species | Dollarweed: checklist + leaf-stalk follow-up (R6) | identified / dollarweed | identified / dollarweed | R6 -> R12 | dollarweed 0.950, florida_betony 0.000 | leaf_stalk_attachment | 0.154 | PASS |
| S3 | species | Florida betony from checklist (R8) | identified / florida_betony | identified / florida_betony | R8 -> R12 | florida_betony 0.800, dollarweed 0.000 | - | 0.067 | PASS |
| S4 | species | Chamberbitter: checklist + seed-capsule follow-up (R10) | identified / chamberbitter | identified / chamberbitter | R10 -> R12 | chamberbitter 0.950, dollarweed 0.000 | seed_capsules_under_branch | 0.146 | PASS |
| S5 | species | Florida betony via tuber follow-up (R9) | identified / florida_betony | identified / florida_betony | R9 -> R12 | florida_betony 0.900, dollarweed 0.000 | underground_parts | 0.147 | PASS |
| S6 | species | Dollarweed via R7 after the leaf-stalk answer is unknown | identified / dollarweed | identified / dollarweed | R7 -> R12 | dollarweed 0.750, florida_betony 0.000 | leaf_stalk_attachment, site_moisture | 0.230 | PASS |
| S7 | species | Crabgrass in summer from R5 alone (season from date) | identified / crabgrass | identified / crabgrass | R5 -> R12 | crabgrass 0.700, dollarweed 0.000 | - | 0.067 | PASS |
| M1 | multiple_rules | Florida betony R8 + R9 combined | identified / florida_betony | identified / florida_betony | R8, R9 -> R12 | florida_betony 0.980, dollarweed 0.000 | - | 0.077 | PASS |
| M2 | multiple_rules | Dollarweed R6 + R7 combined | identified / dollarweed | identified / dollarweed | R6, R7 -> R12 | dollarweed 0.988, florida_betony 0.000 | - | 0.080 | PASS |
| M3 | multiple_rules | Crabgrass R4 + R5 combined in summer | identified / crabgrass | identified / crabgrass | R4, R5 -> R12 | crabgrass 0.985, dollarweed 0.000 | - | 0.075 | PASS |
| U1 | unknown | Betony with extra unknown traits (unknown is not negative evidence) | identified / florida_betony | identified / florida_betony | R8 -> R12 | florida_betony 0.800, dollarweed 0.000 | - | 0.073 | PASS |
| U2 | unknown | Everything unknown | unable_to_identify | unable_to_identify | - -> R11 | dollarweed 0.000, florida_betony 0.000 | leaf_type | 0.147 | PASS |
| C1 | conflict | Crabgrass R4 (0.95) vs betony R9 (0.90): lead 0.05, unresolved | unable_to_identify | unable_to_identify | R4, R9 -> R11 | crabgrass 0.950, florida_betony 0.900 | leaf_arrangement | 0.183 | PASS |
| C2 | separation | Betony R8 (0.80) vs crabgrass R5 (0.70): lead 0.10 < 0.15 | unable_to_identify | unable_to_identify | R5, R8 -> R11 | florida_betony 0.800, crabgrass 0.700 | seedhead, underground_parts | 0.277 | PASS |
| C3 | separation | Crabgrass R4 (0.95) vs betony R8 (0.80): lead exactly 0.15 -> identified | identified / crabgrass | identified / crabgrass | R4, R8 -> R12 | crabgrass 0.950, florida_betony 0.800 | - | 0.080 | PASS |
| L1 | low_confidence | No rule fires and no useful question remains | unable_to_identify | unable_to_identify | - -> R11 | dollarweed 0.000, florida_betony 0.000 | - | 0.065 | PASS |
| F1 | followup | Two follow-ups answered unknown -> unable after 2 attempts | unable_to_identify | unable_to_identify | - -> R11 | dollarweed 0.000, florida_betony 0.000 | underground_parts, leaf_arrangement | 0.203 | PASS |
| F2 | followup | leaf_type unknown: system asks leaf_type, then leaf-stalk attachment | identified / dollarweed | identified / dollarweed | R6 -> R12 | dollarweed 0.950, florida_betony 0.000 | leaf_type, leaf_stalk_attachment | 0.221 | PASS |
| P1 | photo | Blurry close-up -> R1 | photo_retake | photo_retake | R1 | - | - | 0.028 | PASS |
| P2 | photo | Close-up under 640 px -> R1 | photo_retake | photo_retake | R1 | - | - | 0.029 | PASS |
| P3 | photo | Wide photo missing -> R2 | photo_retake | photo_retake | R2 | - | - | 0.029 | PASS |
| P4 | photo | User says wide photo does not show whole patch -> R2 | photo_retake | photo_retake | R2 | - | - | 0.031 | PASS |
| P5 | photo | Dark wide photo -> R3 | photo_retake | photo_retake | R3 | - | - | 0.029 | PASS |

## Part B: end-to-end with the real PhotoChecker

Images: synthetic random-texture JPEGs generated in code.

| ID | Case | Expected valid | Actual valid | Photo rules | ms | Pass |
|----|------|----------------|--------------|-------------|----|------|
| E1 | good synthetic photos | True | True | - | 144.53 | PASS |
| E2 | blurred close-up | False | False | R1 | 132.3 | PASS |
| E3 | close-up 400x300 | False | False | R1 | 75.68 | PASS |
| E4 | very dark wide | False | False | R3 | 108.02 | PASS |

_Scenarios are constructed from the Milestone 2 rule table to exercise each rule and decision path. They measure whether the implementation behaves as designed, not botanical accuracy on real field photos._
