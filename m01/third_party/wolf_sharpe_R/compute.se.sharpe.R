compute.se.sharpe <-
function(ret) 
    {
        ret1 = ret[, 1]
        ret2 = ret[, 2]
        T = length(ret1)
        mu1.hat = mean(ret1)
        mu2.hat = mean(ret2)
        ret1.2 = ret1^2
        ret2.2 = ret2^2
        gamma1.hat = mean(ret1.2)
        gamma2.hat = mean(ret2.2)
              gradient = rep(0, 4)
        gradient[1] = gamma1.hat/(gamma1.hat - mu1.hat^2)^1.5
        gradient[2] = -gamma2.hat/(gamma2.hat - mu2.hat^2)^1.5
        gradient[3] = -0.5 * mu1.hat/(gamma1.hat - mu1.hat^2)^1.5
        gradient[4] = 0.5 * mu2.hat/(gamma2.hat - mu2.hat^2)^1.5
        V.hat = cbind(ret1 - mu1.hat, ret2 - mu2.hat, ret1.2 - gamma1.hat, ret2.2 - gamma2.hat)
        Psi.hat = compute.Psi.hat(V.hat)
        se = as.numeric(sqrt(t(gradient) %*% Psi.hat %*% gradient/T))
        se
    }
