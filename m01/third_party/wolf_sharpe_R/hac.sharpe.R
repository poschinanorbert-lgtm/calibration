hac.sharpe <- function(ret, digits = 3) 
{
  ret1 = ret[, 1]
  ret2 = ret[, 2]
  mu1.hat = mean(ret1)
  mu2.hat = mean(ret2)
  sig1.hat = sd(ret1)
  sig2.hat = sd(ret2)
  SR1.hat = mu1.hat / sig1.hat
  SR2.hat = mu2.hat / sig2.hat
  SRs = round(c(SR1.hat, SR2.hat), digits)
  diff = SR1.hat - SR2.hat
  names(SRs) = c("SR1.hat", "SR2.hat")
  se = compute.se.sharpe(ret)
  se.pw = compute.se.pw.sharpe(ret)
  SEs = round(c(se, se.pw), digits)
  names(SEs) = c("HAC", "HAC.pw")
  PV = 2 * pnorm(-abs(diff)/se)
  PV.pw = 2 * pnorm(-abs(diff)/se.pw)
  PVs = round(c(PV, PV.pw), digits)
  names(PVs) = c("HAC", "HAC.pw")
  list(Sharpe.ratios = SRs, Delta.hat = round(diff, digits), 
       standard.errors = SEs, p.values = PVs)
}
