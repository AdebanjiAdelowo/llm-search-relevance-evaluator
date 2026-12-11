# Milestones and acceptance gates

1. Service and providers. Validate strict responses, exercise cache and failure paths offline,
   and verify the review API can trace recommendations to input records.
2. ESCI and benchmarks. Verify official hashes, preserve the official split and exclude normalized
   query overlap. Sample across locale and class. Fit score cutoffs and choose any confidence
   operating point using development evidence. Freeze model, prompts, and configuration.
3. Feasibility. Run offline end-to-end first and then one cached local model, sequentially at 4096
   context. Record failures and cold/warm latency. Proceed to ESCI after the catalogue download
   is authorized. Verify each locale/class cell and inspect invalids before increasing the sample.
4. Final benchmark. Run locked experiments against the untouched test subset. Publish local
   reports with sample sizes, perturbation outcomes, confidence plots, and reviewed examples.
   Review a stratified disagreement sample before proposing any catalogue or ranking changes.
