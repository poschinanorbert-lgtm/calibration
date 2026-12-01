compute.alpha.hat <-
function(V.hat) 
    {
        dimensions = dim(V.hat)
        T = dimensions[1]
        p = dimensions[2]
        numerator = 0
        denominator = 0
        for (i in (1:p)) {
            fit = ar(V.hat[, i], 0, 1, method = "ols")
            rho.hat = as.numeric(fit[2])
            sig.hat = sqrt(as.numeric(fit[3]))
            numerator = numerator + 4 * rho.hat^2 * sig.hat^4/(1 - rho.hat)^8
            denominator = denominator + sig.hat^4/(1 - rho.hat)^4
        }
        numerator/denominator
    }
