compute.V.hat <-
function(ret) 
    {
        ret1 = ret[, 1]
        ret2 = ret[, 2]
        V.hat = cbind(ret1 - mean(ret1), ret2 - mean(ret2), ret1^2 - 
                      mean(ret1^2), ret2^2 - mean(ret2^2))
        V.hat
    }
