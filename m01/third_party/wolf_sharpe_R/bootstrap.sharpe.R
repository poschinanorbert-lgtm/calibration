bootstrap.sharpe <-
function(ret, b, M, Delta.null = 0, digits = 4)
{
  T <- nrow(ret)
  
  # estimated difference in Sharpe ratios
  Delta.hat <- sharpe.ratio.diff(ret)
  
  # test statistic
  d <- abs(Delta.hat - Delta.null) / compute.se.pw.sharpe(ret)
  
  # bootstrap p-value
  p.value <- 1
  
  for (m in 1:M) {
    
    # circular block bootstrap sample
    ret.star <- ret[cbb.sequence(T, b), ]
    
    # bootstrap Sharpe-ratio difference and standard error
    boot.stats <- boot.stats.sharpe(ret.star, b)
    
    Delta.hat.star <- boot.stats$Delta.hat.star
    se.star <- boot.stats$se.star
    
    # bootstrap test statistic
    d.star <- abs(Delta.hat.star - Delta.hat) / se.star
    
    if (d.star >= d) {
      p.value <- p.value + 1
    }
  }
  
  p.value <- p.value / (M + 1)
  
  list(
    Delta.hat = round(Delta.hat, digits),
    p.value = round(p.value, digits)
  )
}
