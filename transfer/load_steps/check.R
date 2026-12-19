# Independent source replay for the 16 cells and all held-out point estimates.
# replay.py validates the exact bytes before writing them to standard input.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 1L)
book <- jsonlite::read_json(args[[1]], simplifyVector = FALSE)
stream <- file("stdin", "rb")
raw_sav <- readBin(stream, "raw", n = 3127L)
close(stream)
stopifnot(length(raw_sav) == 3126L)
source <- haven::read_sav(raw_sav)
stopifnot(nrow(source) == 20L, ncol(source) == 21L, !anyDuplicated(source$ID))
loads <- c(30, 40, 50, 60)
ref <- as.matrix(source[paste0("EE_", loads)])
labels <- c(KPB4L="K", HWB8="H", HNB7="R", XMB8="X")
watch <- lapply(labels, function(key) as.matrix(source[paste0("EE_", loads, key)]))
same <- function(x, y) {
  stopifnot(length(x) == length(unlist(y)), max(abs(unname(x) - unlist(y))) < 0.00000051)
}

for (id in names(labels)) {
  for (s in seq_along(loads)) {
    z <- abs(watch[[id]][, s] - ref[, s]) * 100 / ref[, s]
    z <- z[!is.na(z)]
    p <- book$table_2[[id]][[s]]
    same(c(length(z), mean(z), sd(z)), c(p$sav_n, p$sav_mape, p$sav_sd))
    stopifnot(p$matches == (length(z) == p$table_n &&
                round(mean(z), 1) == p$table_mape && round(sd(z), 1) == p$table_sd))
  }
}

# Brute-force breakpoints of the convex piecewise linear loss, including both endpoints.
# Unlike the Python weighted-quantile solver this evaluates every distinct candidate.
fit <- function(ref, device, i) {
  center <- apply(ref[-i, , drop=FALSE], 2, median, na.rm=TRUE)
  dc <- apply(device[-i, , drop=FALSE], 2, median, na.rm=TRUE)
  y <- sweep(ref[-i, , drop=FALSE], 2, center)
  x <- sweep(device[-i, , drop=FALSE], 2, dc)
  z <- y / x
  candidates <- sort(unique(c(0, z[is.finite(z) & z > 0 & z < 1], 1)))
  risk <- vapply(candidates, function(b) {
    mean(rowMeans(abs(y - b*x), na.rm=TRUE))
  }, numeric(1))
  slope <- candidates[which(risk <= min(risk) + 1e-12)[1]]
  enhanced <- center + slope * (device[i, ] - dc)
  c(base=mean(abs(ref[i, ] - center), na.rm=TRUE),
    raw=mean(abs(ref[i, ] - device[i, ]), na.rm=TRUE),
    load_plus_reading=mean(abs(ref[i, ] - enhanced), na.rm=TRUE))
}

for (group in names(book$panels)) {
  devices <- switch(group, all_four=names(labels), table_matched=c("KPB4L","XMB8"), group)
  for (target in c("stage", "change")) {
    values <- c(list(ref=ref), watch[devices])
    if (target == "change") {
      values <- lapply(values, function(a) a[,2:4] - a[,1:3])
    }
    valid <- Reduce("&", lapply(values, is.finite))
    values <- lapply(values, function(a) {
      a[!valid] <- NA_real_
      a[rowSums(valid)>0, , drop=FALSE]
    })
    t <- book$panels[[group]][[target]]
    same(nrow(values$ref), t$riders)
    same(colSums(valid), t$by_load_or_step)
    same(sum(valid), t$pairs)
    if (target == "change") {
      same(mean(rowMeans(abs(values$ref), na.rm=TRUE)), t$no_change_mae)
    }
    for (id in devices) {
      losses <- vapply(seq_len(t$riders), function(i) fit(values$ref, values[[id]], i), numeric(3))
      same(mean(losses["base", ]), t$load_only_mae)
      for (key in c("raw","load_plus_reading")) {
        result <- t$devices[[id]][[key]]
        d <- losses[key, ] - losses["base", ]
        same(mean(losses[key, ]), result$mae)
        same(mean(d), result$minus_load)
        same(c(sum(d < -1e-10), sum(abs(d) <= 1e-10), sum(d > 1e-10)), result$riders_better_equal_worse)
      }
    }
  }
}
cat("R verified all 16 source cells, 12 sample masks and 40 rule comparisons.\n")
