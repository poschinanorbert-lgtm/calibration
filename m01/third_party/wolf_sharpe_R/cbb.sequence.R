cbb.sequence <-
function(T, b)
{
  l <- floor(T / b)
  
  start.points <- sample.int(T, l, replace = TRUE)
  
  sequence <- as.vector(
    outer(0:(b - 1), start.points - 1,
          function(offset, start) (start + offset) %% T + 1)
  )
  
  sequence
}
