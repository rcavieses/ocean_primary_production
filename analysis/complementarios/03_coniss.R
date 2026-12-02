#!/usr/bin/env Rscript
# Análisis 3: agrupamiento jerárquico con restricción cronológica (CONISS; Grimm, 1987; rioja::chclust) sobre la matriz
# anual estandarizada (distancia euclidiana) y número de grupos con el modelo de vara quebrada (Bennett, 1996; rioja::bstick).
# Uso: Rscript 03_coniss.R <matrices.csv> <carpeta de tablas>
#   matrices.csv: columnas version, tipo_anio, anio y una columna por variable estandarizada (NA = variable no incluida).
suppressPackageStartupMessages(library(rioja))
args <- commandArgs(trailingOnly = TRUE)
M <- read.csv(args[1], check.names = FALSE, fileEncoding = "UTF-8")
out <- args[2]
grp <- list(); bs <- list()
for (key in unique(paste(M$version, M$tipo_anio, sep = "||"))) {
  kk <- strsplit(key, "||", fixed = TRUE)[[1]]
  x <- M[M$version == kk[1] & M$tipo_anio == kk[2], ]
  x <- x[order(x$anio), ]
  X <- as.matrix(x[, !(names(x) %in% c("version", "tipo_anio", "anio"))])
  X <- X[, colSums(is.na(X)) == 0, drop = FALSE]
  cl <- chclust(dist(X), method = "coniss")
  b <- bstick(cl, ng = min(10, nrow(X) - 1), plot = FALSE)
  # número de grupos: b$nGroups empieza en 2; se cuentan las particiones sucesivas (2, 3, ...) cuya reducción de la
  # dispersión supera a la vara quebrada; si la de 2 grupos no la supera, no hay zonación significativa (1 grupo)
  ok <- b$dispersion > b$bstick
  ngroups <- if (!ok[1]) 1 else { j <- which(!ok)[1]; if (is.na(j)) max(b$nGroups) else b$nGroups[j - 1] }
  g <- cutree(cl, k = ngroups)
  grp[[key]] <- data.frame(version = kk[1], tipo_anio = kk[2], anio = x$anio, grupo = g, n_grupos = ngroups,
                           n_variables = ncol(X))
  bs[[key]] <- data.frame(version = kk[1], tipo_anio = kk[2], n_grupos = b$nGroups, dispersion = b$dispersion,
                          vara_quebrada = b$bstick, supera = b$dispersion > b$bstick)
  # partición en 2 y 3 grupos, para referencia
  for (kx in 2:3) grp[[key]][[paste0("grupo_k", kx)]] <- cutree(cl, k = kx)
}
write.csv(do.call(rbind, grp), file.path(out, "A3_coniss_grupos.csv"), row.names = FALSE, fileEncoding = "UTF-8")
write.csv(do.call(rbind, bs), file.path(out, "A3_coniss_vara_quebrada.csv"), row.names = FALSE, fileEncoding = "UTF-8")
cat("rioja", as.character(packageVersion("rioja")), "\n")
