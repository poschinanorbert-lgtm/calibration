compute.Gamma.hat <-
function (V.hat, j) 
    {
        dimensions = dim(V.hat)
        T = dimensions[1]
        p = dimensions[2]
        Gamma.hat = matrix(0, p, p)
        if (j >= T) 
            stop("j must be smaller than the row dimension!")
        for (i in ((j + 1):T)) Gamma.hat = Gamma.hat + V.hat[i, ] %*% 
             t(V.hat[i - j, ])
        Gamma.hat = Gamma.hat/T
        Gamma.hat
    }
