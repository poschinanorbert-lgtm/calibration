boot.stats.sharpe <- function(retStar, b)
  {
    T <- nrow(retStar)
    
    # check that retStar consists of complete blocks
    if (T %% b != 0) {
      stop("The number of observations in retStar must be a multiple of b.")
    }
    
    l <- T / b
    
    # keep names simpler for coding
    ret <- retStar
    
    # estimated difference in Sharpe ratios
    Delta.hat.star <- sharpe.ratio.diff(ret)
    
    # sample moments
    ret1 <- ret[, 1]
    ret2 <- ret[, 2]
    
    mu1.hat <- mean(ret1)
    mu2.hat <- mean(ret2)
    gamma1.hat <- mean(ret1^2)
    gamma2.hat <- mean(ret2^2)
    
    # gradient
    gradient <- rep(0, 4)
    
    gradient[1] <- gamma1.hat / (gamma1.hat - mu1.hat^2)^1.5
    gradient[2] <- -gamma2.hat / (gamma2.hat - mu2.hat^2)^1.5
    gradient[3] <- -0.5 * mu1.hat / (gamma1.hat - mu1.hat^2)^1.5
    gradient[4] <- 0.5 * mu2.hat / (gamma2.hat - mu2.hat^2)^1.5
    
    # moment conditions
    y <- cbind(
      ret1 - mu1.hat,
      ret2 - mu2.hat,
      ret1^2 - gamma1.hat,
      ret2^2 - gamma2.hat
    )
    
    # block sums, scaled by square root of b
    blockIndex <- rep(1:l, each = b)
    yBlocks <- rowsum(
      y,
      blockIndex
    ) / sqrt(b)
    
    # covariance matrix of block sums
    Psi.hat.star <- crossprod(yBlocks) / l
    Psi.hat.star <- (T / (T - 4)) * Psi.hat.star
    
    # bootstrap standard error
    se.star <- sqrt(
      as.numeric(t(gradient) %*% Psi.hat.star %*% gradient) / T
    )
    
    list(
      Delta.hat.star = Delta.hat.star,
      se.star = se.star
    )
  }
