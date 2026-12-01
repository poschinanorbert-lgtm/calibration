compute.se.pw.sharpe <-
function (ret) 
{
    ret1 = ret[, 1]
    ret2 = ret[, 2]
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
    T = length(ret1)
    V.hat = cbind(ret1 - mu1.hat, ret2 - mu2.hat, ret1.2 - gamma1.hat, ret2.2 - gamma2.hat)
    A.ls = matrix(0, 4, 4)
    V.star = matrix(0, T - 1, 4)
    reg1 = V.hat[1:T - 1, 1]
    reg2 = V.hat[1:T - 1, 2]
    reg3 = V.hat[1:T - 1, 3]
    reg4 = V.hat[1:T - 1, 4]
    X = cbind(reg1, reg2, reg3, reg4)
    # check whether the prewhitening regression is numerically well-conditioned
    if (rcond(crossprod(X)) < 1e-10) {
      return(compute.se.sharpe(ret))
    }
    for (j in (1:4)) {
        fit = lm(V.hat[2:T, j] ~ -1 + reg1 + reg2 + reg3 + reg4)
        A.ls[j, ] = as.numeric(fit$coef)
        V.star[, j] = as.numeric(fit$resid)
    }
    svd.A = svd(A.ls)
    d = svd.A$d
    d.adj = d
    for (i in (1:4)) {
        if (d[i] > 0.97) 
            d.adj[i] = 0.97
        else if (d[i] < -0.97) 
            d.adj[i] = -0.97
    }
    A.hat = svd.A$u %*% diag(d.adj) %*% t(svd.A$v)
    D = solve(diag(4) - A.hat)
    reg.mat = rbind(reg1, reg2, reg3, reg4)
    for (j in (1:4)) {
        V.star[, j] = V.hat[2:T, j] - A.hat[j, ] %*% reg.mat
    }
    Psi.hat = compute.Psi.hat(V.star)
    Psi.hat = D %*% Psi.hat %*% t(D)
    se = as.numeric(sqrt(gradient %*% Psi.hat %*% gradient/T))
    se
}
