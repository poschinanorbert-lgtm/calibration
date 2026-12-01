sb.sequence <-
function(T, b.av, length = T) 
    {
        index.sequence = c(1:T, 1:T)
        sequence = rep(0, length + T)
        current = 0
        while (current < length) {
            start = sample(1:T, 1)
            b = rgeom(1, 1/b.av) + 1
            sequence[(current + 1):(current + b)] = index.sequence[start:(start + b - 1)]
            current = current + b
        }
        sequence[1:length]
    }
