# Design

## Decisions

**Only sales, never the stock count.** The stock count is what we suspect, so using it would hide
the problem.

**Five checks.** Staff have a few minutes, not hours. A short list that is right half the time gets
done. A long one does not.

**Learn from the checks.** Tools based on a fixed rule never find out whether they were right. Here
every check is also a lesson, and shops with no history of answers can start on day one.

**Evenings are a second teacher.** Nobody has to check a shelf to learn that it sold again at 5 pm.
Every evening the tool looks back at 3 pm and gives each unchecked shelf a chance of having been
empty: none if it sold again, otherwise higher the more sales it should have made. Three choices:

- Checked shelves are left out, because staff may have refilled them.
- Shops with no evening sales are left out. They were closed, or their sales are not loaded yet.
- At most 500 shelves are kept per evening, written once and never changed, so a model can still be
  rebuilt exactly.

The idea of learning from labels that are plentiful but imperfect is known as weak supervision. We
found no paper or tool that uses later sales this way to find empty shelves. We may have missed one.

**Past checks are clues too.** A shelf found empty again and again is likely to be empty again. This
added about 3 points.

**No model files.** `checks` stores the clues as they were when the list was made, and `models`
stores when each model was trained. Training is repeatable, so the live model is rebuilt from those
rows and the evenings known then. Nothing opaque is loaded from disk, and every list can be traced to the answers behind it. The
scikit-learn version should stay the same between rebuilds.

**Corrections keep their first time.** If staff fix an answer later, models that learned from it
still include it, with the right value.

**One daily job, no queue.** A chain of 50 shops needs one list per shop per day. A loop that sleeps
until 3 pm is enough.

## Research

- [DeHoratius and Raman, 2008](https://ideas.repec.org/a/inm/ormnsc/v54y2008i4p627-641.html): 65% of
  nearly 370,000 stock records in 37 stores were wrong.
- [Rekik and others](https://arxiv.org/abs/2506.05357): in 11 grocery stores, counting stock raised
  sales by 11%, mostly on items where the system showed more than there was.
- [DeHoratius and others, 2023](https://pubsonline.informs.org/doi/10.1287/msom.2022.1119): compares
  ways to choose which items to count. A low recorded stock level pointed best to unknown empty
  shelves.
- [Montoya and Gonzalez](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3154600): a hidden
  Markov model on till data found 63% of empty shelves with 16% false alerts, for 14 products in 10
  stores.
- [ECR Retail Loss](https://ecrloss.com/research-paper/predicting-inventory-record-inaccuracy/):
  learned from 1.3 million stock counts at six grocers which records are wrong. It needs those counts
  first.
- [Dal Pozzolo and others, 2015](https://doi.org/10.1109/IJCNN.2015.7280527): fraud teams have the
  same two teachers, a few quick answers from investigators and many late ones. They train two
  models. For shelves, one model with weights did as well or better.
- [Zhang and others, 2022](https://arxiv.org/abs/2208.01704): training on rules of thumb instead of
  hand-made answers.
- [FreshRetailNet-50K](https://arxiv.org/abs/2505.16319): the data used here.

## Other tools

- [RELEX](https://www.relexsolutions.com/resources/smarter-inventory-management/) and
  [invent.ai](https://www.invent.ai/phantom-inventory) sell this to large retailers, and say their
  products improve over time.
- [Simbe](https://www.simberobotics.com/insights/when-stock-lies-how-phantom-inventory-disrupts-retail-and-how-to-solve-it/blog)
  sends a robot to look at the shelves.
- Several open projects flag items with no recent sales. The four we read closely are tested on
  problems their authors planted, and none describes learning from checks.

We found no open tool that learns from daily checks and is measured on real empty shelves. We may
have missed one.
