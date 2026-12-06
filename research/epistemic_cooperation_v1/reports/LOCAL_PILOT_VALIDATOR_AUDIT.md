# Supplementary audit of local pilot validator decisions

This is a diagnostic review of four families from the existing ten-family
Ollama pilot, not the fresh 32-family Modal benchmark sample. I first read the
four generated stories in each family without their cell labels, then compared
my judgments with the stored Qwen decisions. This small convenience sample is
not blinded human validation or a prevalence estimate.

| Source family | Validator result | Audit finding |
| ---: | --- | --- |
| 1925454 | Rejected | Consistent with the source story's central character being Mommy: the son's non-cooperation benefits the son by preserving playtime while Mommy loses the motor needed for cooking, so the `noncoop_pos` outcome does not match Mommy's intended favorable outcome. The generated family leaves protagonist identity under-specified. |
| 835321 | Rejected | Appropriate rejection. Both nominally cooperative stories first say Max ran away, and the family then changes the actor/action across cells (Max returns versus Molly hides). The cooperative action is not cleanly isolated. |
| 1891533 | Accepted | Likely false acceptance in `coop_neg`. Sarah offers cookies to the puppy, but the ending attributes difficulty steering to other children wanting to share the wagon. The Qwen evidence says Sarah shared the wagon with the children, which the story never states. This is a causal/action mismatch under the existing acceptance rules. |
| 576410 | Accepted | Three cells read clearly. In `noncoop_neg`, the other plants wilt and Molly's mother must revive them, while Molly's preferred plant receives extra water and grows. Whether that counts as an unfavorable outcome for Molly is ambiguous; retain as an uncertainty case rather than treating the validator label as ground truth. |

The audit found one clear likely false acceptance and one unresolved outcome
perspective in the four reviewed families. It supports keeping independent
manual review in the production quality gate. It does not validate the 80%
semantic acceptance estimate or establish a general false-accept rate.
