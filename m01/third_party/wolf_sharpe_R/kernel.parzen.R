kernel.parzen <-
function(x) 
    {
        if (abs(x) <= 0.5) 
            result = 1 - 6 * x^2 + 6 * abs(x)^3
        else if (abs(x) <= 1) 
            result = 2 * (1 - abs(x))^3
        else
            result = 0
        result
    }
