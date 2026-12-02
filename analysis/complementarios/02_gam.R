#!/usr/bin/env Rscript
# Análisis 2, paso 4: GAM de las anomalías log10 de diatomeas frente a NO3 (50-150 m), Si:N (50-150 m), TSM y capa de
# mezcla (anomalías estandarizadas), mgcv, suavizadores de base de regresión con k = 4, REML.
# Reporta devianza explicada, edf y p de cada suavizador, efectos parciales (con EE) y, como comprobación, el mismo
# modelo con errores AR(1) (gamm + corAR1), porque las p del GAM suponen residuos independientes.
# Uso: Rscript 02_gam.R <datos.csv> <carpeta de tablas>
suppressPackageStartupMessages({library(mgcv); library(nlme)})
set.seed(20261202)
args <- commandArgs(trailingOnly = TRUE)
d <- read.csv(args[1], check.names = FALSE, fileEncoding = "UTF-8")
out <- args[2]
preds <- c("NO3_50_150", "SiN_50_150", "TSM", "CM")
fsm <- DIATO ~ s(NO3_50_150, k = 4) + s(SiN_50_150, k = 4) + s(TSM, k = 4) + s(CM, k = 4)
res <- list(); sm <- list(); pe <- list()
for (key in unique(paste(d$version, d$dominio, sep = "||"))) {
  kk <- strsplit(key, "||", fixed = TRUE)[[1]]
  x <- d[d$version == kk[1] & d$dominio == kk[2], ]
  x <- x[order(x$mes), ]; x$t <- seq_len(nrow(x))
  m <- gam(fsm, data = x, method = "REML")
  m0 <- gam(DIATO ~ s(TSM, k = 4), data = x, method = "REML")
  ml <- lm(DIATO ~ NO3_50_150 + SiN_50_150 + TSM + CM, data = x)
  s <- summary(m)
  ar <- tryCatch({
    g <- gamm(fsm, data = x, correlation = corAR1(form = ~ t), method = "REML")
    sg <- summary(g$gam)
    list(p = sg$s.table[, "p-value"], phi = as.numeric(coef(g$lme$modelStruct$corStruct, unconstrained = FALSE)))
  }, error = function(e) list(p = rep(NA, 4), phi = NA))
  res[[key]] <- data.frame(version = kk[1], dominio = kk[2], n = nrow(x), devianza_explicada = s$dev.expl,
                           R2_ajustado = s$r.sq, REML = m$gcv.ubre, AIC = AIC(m),
                           devianza_explicada_solo_TSM = summary(m0)$dev.expl, R2_lineal_mismos_predictores = summary(ml)$r.squared,
                           AIC_lineal = AIC(ml), phi_AR1_gamm = ar$phi)
  st <- s$s.table
  sm[[key]] <- data.frame(version = kk[1], dominio = kk[2], termino = rownames(st), edf = st[, "edf"], F = st[, "F"],
                          p = st[, "p-value"], p_gamm_AR1 = ar$p)
  for (v in preds) {
    grid <- seq(quantile(x[[v]], 0.02), quantile(x[[v]], 0.98), length.out = 60)
    nd <- as.data.frame(lapply(preds, function(z) if (z == v) grid else rep(0, 60))); names(nd) <- preds
    pr <- predict(m, newdata = nd, type = "terms", se.fit = TRUE)
    col <- paste0("s(", v, ")")
    pe[[paste(key, v)]] <- data.frame(version = kk[1], dominio = kk[2], predictor = v, x = grid,
                                      fit = pr$fit[, col], se = pr$se.fit[, col])
  }
}
R <- do.call(rbind, res); S <- do.call(rbind, sm); P <- do.call(rbind, pe)
S$q_BH <- p.adjust(S$p, "BH")
write.csv(R, file.path(out, "A2_gam_resumen.csv"), row.names = FALSE, fileEncoding = "UTF-8")
write.csv(S, file.path(out, "A2_gam_suavizadores.csv"), row.names = FALSE, fileEncoding = "UTF-8")
write.csv(P, file.path(out, "A2_gam_efectos_parciales.csv"), row.names = FALSE, fileEncoding = "UTF-8")
print(R, digits = 3); print(S, digits = 3)
cat("mgcv", as.character(packageVersion("mgcv")), "\n")
