sharpe.ratio.diff <-
function(ret) 
    {
        ret1 = ret[, 1]
        ret2 = ret[, 2]
        mu1.hat = mean(ret1)
        mu2.hat = mean(ret2)
        sig1.hat = sd(ret1)
        sig2.hat = sd(ret2)
        diff = mu1.hat / sig1.hat - mu2.hat / sig2.hat
        diff
    }
