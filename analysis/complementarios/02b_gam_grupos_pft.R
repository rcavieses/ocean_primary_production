#!/usr/bin/env Rscript
# Análisis 2b: GAM y GAMM-AR(1) para todos los grupos de fitoplancton y métricas de composición relativa
# frente a NO3 (50-150 m), Si:N (50-150 m), TSM y capa de mezcla (anomalías estandarizadas).
# Mismo esquema que 02_gam.R (mgcv, k = 4, REML + comprobación AR(1) con nlme::corAR1),
# añadiendo el modelo físico base (TSM + CM) para aislar la devianza incremental de nutrientes.
#
# Uso: Rscript 02b_gam_grupos_pft.R <datos.csv> <carpeta_tablas>
suppressPackageStartupMessages({library(mgcv); library(nlme)})
set.seed(20261202)
args <- commandArgs(trailingOnly = TRUE)
d <- read.csv(args[1], check.names = FALSE, fileEncoding = "UTF-8")
out <- args[2]
preds <- c("NO3_50_150", "SiN_50_150", "TSM", "CM")
fsm <- y ~ s(NO3_50_150, k = 4) + s(SiN_50_150, k = 4) + s(TSM, k = 4) + s(CM, k = 4)
fsm_fis <- y ~ s(TSM, k = 4) + s(CM, k = 4)

res <- list(); sm <- list(); pe <- list()
keys <- unique(paste(d$familia, d$respuesta, d$version, d$dominio, sep = "||"))

for (key in keys) {
  kk <- strsplit(key, "||", fixed = TRUE)[[1]]
  fam <- kk[1]; resp <- kk[2]; ver <- kk[3]; dom <- kk[4]
  x <- d[d$familia == fam & d$respuesta == resp & d$version == ver & d$dominio == dom, ]
  x <- x[order(x$mes), ]; x$t <- seq_len(nrow(x))
  if (nrow(x) < 60) next

  m <- gam(fsm, data = x, method = "REML")
  m0 <- gam(y ~ s(TSM, k = 4), data = x, method = "REML")
  mf <- gam(fsm_fis, data = x, method = "REML")
  ml <- lm(y ~ NO3_50_150 + SiN_50_150 + TSM + CM, data = x)
  s <- summary(m)

  ar <- tryCatch({
    g <- gamm(fsm, data = x, correlation = corAR1(form = ~ t), method = "REML")
    sg <- summary(g$gam)
    list(
      edf = sg$s.table[, "edf"],
      F = sg$s.table[, "F"],
      p = sg$s.table[, "p-value"],
      phi = as.numeric(coef(g$lme$modelStruct$corStruct, unconstrained = FALSE)),
      R2_adj = sg$r.sq
    )
  }, error = function(e) {
    list(edf = rep(NA, 4), F = rep(NA, 4), p = rep(NA, 4), phi = NA, R2_adj = NA)
  })

  dev_full <- s$dev.expl
  dev_tsm <- summary(m0)$dev.expl
  dev_fis <- summary(mf)$dev.expl

  res[[key]] <- data.frame(
    familia = fam, respuesta = resp, version = ver, dominio = dom, n = nrow(x),
    devianza_explicada = dev_full,
    R2_ajustado = s$r.sq,
    devianza_solo_TSM = dev_tsm,
    devianza_TSM_CM = dev_fis,
    delta_dev_nutrientes = dev_full - dev_fis,
    R2_lineal_mismos_predictores = summary(ml)$r.squared,
    REML = m$gcv.ubre, AIC = AIC(m), AIC_fis = AIC(mf), AIC_lineal = AIC(ml),
    phi_AR1_gamm = ar$phi, R2_adj_gamm_AR1 = ar$R2_adj,
    stringsAsFactors = FALSE
  )

  st <- s$s.table
  sm[[key]] <- data.frame(
    familia = fam, respuesta = resp, version = ver, dominio = dom,
    termino = rownames(st),
    edf = st[, "edf"], F = st[, "F"], p = st[, "p-value"],
    edf_gamm_AR1 = ar$edf, F_gamm_AR1 = ar$F, p_gamm_AR1 = ar$p,
    stringsAsFactors = FALSE
  )

  # Guardar efectos parciales para Polígono (principal y sensibilidades)
  if (dom %in% c("Polígono", "Polígono|prof")) {
    for (v in preds) {
      grid <- seq(quantile(x[[v]], 0.02), quantile(x[[v]], 0.98), length.out = 60)
      nd <- as.data.frame(lapply(preds, function(z) if (z == v) grid else rep(0, 60)))
      names(nd) <- preds
      pr <- predict(m, newdata = nd, type = "terms", se.fit = TRUE)
      col <- paste0("s(", v, ")")
      pe[[paste(key, v)]] <- data.frame(
        familia = fam, respuesta = resp, version = ver, dominio = dom,
        predictor = v, x = grid, fit = pr$fit[, col], se = pr$se.fit[, col],
        stringsAsFactors = FALSE
      )
    }
  }
}

R <- do.call(rbind, res)
S <- do.call(rbind, sm)
P <- do.call(rbind, pe)

# Corrección BH dentro de cada (familia, version)
S$q_BH <- NA_real_
S$q_BH_gamm_AR1 <- NA_real_
for (fk in unique(paste(S$familia, S$version, sep = "||"))) {
  idx <- paste(S$familia, S$version, sep = "||") == fk
  S$q_BH[idx] <- p.adjust(S$p[idx], "BH")
  ok <- idx & is.finite(S$p_gamm_AR1)
  if (any(ok)) S$q_BH_gamm_AR1[ok] <- p.adjust(S$p_gamm_AR1[ok], "BH")
}

write.csv(R, file.path(out, "A2b_gam_pft_resumen.csv"), row.names = FALSE, fileEncoding = "UTF-8")
write.csv(S, file.path(out, "A2b_gam_pft_suavizadores.csv"), row.names = FALSE, fileEncoding = "UTF-8")
write.csv(P, file.path(out, "A2b_gam_pft_efectos_parciales.csv"), row.names = FALSE, fileEncoding = "UTF-8")

cat("GAM/GAMM-AR1 completado:", nrow(R), "modelos,", nrow(S), "términos.\n")
cat("Resumen Polígono (principal):\n")
print(R[R$version == "principal" & R$dominio == "Polígono",
        c("respuesta", "n", "devianza_solo_TSM", "devianza_TSM_CM", "devianza_explicada",
          "delta_dev_nutrientes", "phi_AR1_gamm")], digits = 3, row.names = FALSE)
