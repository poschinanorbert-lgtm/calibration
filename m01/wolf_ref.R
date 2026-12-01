# t116u differential reference: run Michael Wolf's ORIGINAL R routines (m01/third_party/wolf_sharpe_R, BSD-2) on
# synthetic series written by m01/wolf_ref_diff.py. Usage: Rscript m01/wolf_ref.R <dir>
args <- commandArgs(trailingOnly = TRUE); d <- args[1]
src <- file.path("m01", "third_party", "wolf_sharpe_R")
for (f in list.files(src, pattern = "\\.R$", full.names = TRUE)) source(f)
cases <- read.csv(file.path(d, "cases.csv"))
out <- NULL; boot <- NULL
for (k in seq_len(nrow(cases))) {
  id <- cases$id[k]; b <- cases$b[k]
  ret <- as.matrix(read.csv(file.path(d, paste0("ret_", id, ".csv")), header = FALSE))
  V <- compute.V.hat(ret)
  fit <- ar(V[, 1], 0, 1, method = "ols")
  T <- nrow(ret); S <- min(2.6614 * (compute.alpha.hat(V) * T)^0.2, T - 1)
  idx <- as.matrix(read.csv(file.path(d, paste0("idx_", id, ".csv")), header = FALSE)) + 1
  D <- sharpe.ratio.diff(ret); dd <- abs(D) / compute.se.pw.sharpe(ret); cnt <- 1
  for (m in seq_len(nrow(idx))) {
    bs <- boot.stats.sharpe(ret[idx[m, ], ], b)
    if (abs(bs$Delta.hat.star - D) / bs$se.star >= dd) cnt <- cnt + 1
    boot <- rbind(boot, data.frame(id = id, m = m, delta_star = bs$Delta.hat.star, se_star = bs$se.star))
  }
  out <- rbind(out, data.frame(id = id, delta = sharpe.ratio.diff(ret), se = compute.se.sharpe(ret),
                               se_pw = compute.se.pw.sharpe(ret), alpha_hat = compute.alpha.hat(V), S = S,
                               ar1_rho = as.numeric(fit[2]), ar1_var = as.numeric(fit[3]),
                               p_two_sided = cnt / (nrow(idx) + 1)))
}
write.csv(out, file.path(d, "r_det.csv"), row.names = FALSE)
write.csv(boot, file.path(d, "r_boot.csv"), row.names = FALSE)
cat("R", R.version.string, "cases", nrow(cases), "\n")
