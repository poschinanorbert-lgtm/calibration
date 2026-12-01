compute.Psi.hat <-
function(V.hat) 
    {
        T = length(V.hat[, 1])
        alpha.hat = compute.alpha.hat(V.hat)
        S.star = 2.6614 * (alpha.hat * T)^0.2
        S.star = min(S.star, T - 1)
        Psi.hat = compute.Gamma.hat(V.hat, 0)
        j = 1
        while (j < S.star) {
            Gamma.hat = compute.Gamma.hat(V.hat, j)
            Psi.hat = Psi.hat + kernel.parzen(j/S.star) * (Gamma.hat + t(Gamma.hat))
            j = j + 1
        }
        Psi.hat = (T/(T - 4)) * Psi.hat
        Psi.hat
    }
