## T8. Ejemplo 2 (levamisol): figuras con los datos públicos.
## Uso:  Rscript --vanilla T8_figuras_colon.R     (deja PDF y PNG en g/)
## Datos: survival::colon (paquete survival de R), fallecimientos (etype == 2), estadio C.
library(survival)
anual <- 52                        # semanas por año (13 meses lunares de 4 semanas)
d <- subset(survival::colon, etype == 2); d$sem <- d$time/7
nom <- c("Control", "Lev", "Lev+5-FU"); col <- c("#555555", "#2E9E4F", "#0B6FB8"); lt <- c(1, 5, 1)
tinta <- "#333333"; acento <- "#990000"
sf <- survfit(Surv(sem, status) ~ rx, d)
curva <- function(i) { x <- sf[i]; list(t = c(0, x$time), s = 100*c(1, x$surv)) }

figura <- function(nombre, ancho, alto, dibujo) {
  for (tipo in c("pdf", "png")) {
    f <- file.path("g", paste0(nombre, ".", tipo))
    if (tipo == "pdf") cairo_pdf(f, ancho/2.54, alto/2.54, family = "TeX Gyre Pagella", pointsize = 8)
    else png(f, ancho, alto, units = "cm", res = 250, type = "cairo", family = "TeX Gyre Pagella", pointsize = 8)
    dibujo(); invisible(dev.off())
  }
  cat("OK     g/", nombre, ".pdf\n", sep = "")
}

## --- Kaplan-Meier: semanas; rejilla fina (4 semanas, 1 punto) y gruesa (1 año, 5 puntos)
km <- function(lectura = FALSE) {
  xm <- 9*anual
  par(mar = c(8.1, 6.4, .4, 1.5), mgp = c(2, .4, 0), xaxs = "i", yaxs = "i", col.axis = tinta, lend = 1)
  plot(NA, xlim = c(0, xm), ylim = c(25, 100), axes = FALSE, xlab = "", ylab = "")
  abline(v = seq(0, xm, 4), h = 25:100, col = "#EDEDED", lwd = .35)
  abline(v = seq(0, xm, anual), h = seq(25, 100, 5), col = "#C4C4C4", lwd = .6)
  for (i in 1:3) { k <- curva(i); lines(k$t, k$s, type = "s", col = col[i], lwd = 1.5, lty = lt[i]) }
  axis(1, seq(0, xm, 4), FALSE, tcl = -.18, lwd = 0, lwd.ticks = .4)
  axis(1, seq(0, xm, anual), lwd = .7, tcl = -.4, cex.axis = .95)
  axis(2, 25:100, FALSE, tcl = -.18, lwd = 0, lwd.ticks = .4)
  axis(2, seq(25, 100, 5), FALSE, lwd = .7, tcl = -.4)
  mtext(paste0(seq(25, 100, 5), " %"), 2, .6, at = seq(25, 100, 5), las = 1, cex = if (lectura) .8 else .92, col = tinta)
  mtext("Siguen vivos", 2, 3.1, col = tinta)
  mtext(paste0(1:9, c(" año", rep(" años", 8))), 1, 1.35, at = (1:9)*anual, cex = .72, col = "#777777")
  mtext("Semanas desde el sorteo", 1, 2.35, col = tinta)
  mtext("Vivos y en seguimiento al principio de la semana", 1, 3.6, at = 0, adj = 0, cex = .85, font = 2, col = tinta)
  n <- sapply(1:3, function(i) summary(sf[i], times = seq(0, xm, anual), extend = TRUE)$n.risk)
  for (i in 1:3) {
    y <- 3.6 + (4 - i)*.95 
    mtext(nom[i], 1, y, at = -14, adj = 1, cex = .8, col = tinta)
    mtext(n[, i], 1, y, at = seq(0, xm, anual), cex = .8, col = tinta)
  }
  if (!lectura) {
    legend(306, 98.5, rev(nom), col = rev(col), lty = rev(lt), lwd = 1.5, bg = "white", box.col = "#C4C4C4", seg.len = 2.6, text.col = tinta)
    return(invisible())
  }
  ## Lectura a los 3 años y mediana en el grupo control
  t0 <- 3*anual; s <- 100*summary(sf, times = t0)$surv; med <- quantile(sf, .5)$quantile[1]
  segments(t0, 25, t0, s[3], col = acento, lwd = 1.2); segments(0, s[c(1, 3)], t0, s[c(1, 3)], col = acento, lwd = 1, lty = 3)
  points(rep(t0, 2), s[c(1, 3)], pch = 21, bg = col[c(1, 3)], col = "white", cex = 1.3)
  arrows(t0 + 5, s[1], t0 + 5, s[3], code = 3, length = .04, col = acento, lwd = 1.2)
  segments(0, 50, med, 50, col = acento, lwd = 1, lty = 3); segments(med, 50, med, 25, col = acento, lwd = 1, lty = 3)
  points(med, 50, pch = 21, bg = col[1], col = "white", cex = 1.3)
  num <- function(x, y, t) { points(x, y, pch = 21, bg = acento, col = "white", cex = 2.5); text(x, y, t, col = "white", font = 2, cex = .85) }
  num(40, s[1], 1); num(t0 + 15, mean(s[c(1, 3)]), 2); num(med - 60, 50, 3); num(416, 32, 4)
  arrows(416, 34.5, 416, 38.6, length = .05, col = acento, lwd = 1)
  legend(306, 98.5, rev(nom), col = rev(col), lty = rev(lt), lwd = 1.5, bg = "white", box.col = "#C4C4C4", seg.len = 2.6, text.col = tinta)
}
figura("fig_colon_km", 11.8, 7.2, function() km())
figura("fig_colon_km_lectura", 11.8, 5.9, function() km(TRUE))

## --- Tasas por año de seguimiento, con su tabla de muertes y personas-año
sp <- survSplit(Surv(sem, status) ~ rx + id, d, cut = (1:7)*anual, episode = "ano")
sp$pt <- (sp$sem - sp$tstart)/anual
D <- xtabs(status ~ ano + rx, sp); P <- xtabs(pt ~ ano + rx, sp); L <- 100*D/P
tasas <- function() {
  layout(1:2, heights = c(3.4, 3.5))
  par(cex = 1, mai = c(.75, 3.4, .15, 1.05)/2.54, mgp = c(2, .35, 0), xaxs = "i", yaxs = "i", col.axis = tinta, lend = 1)
  plot(NA, xlim = c(0, 7), ylim = c(0, 22), axes = FALSE, xlab = "", ylab = "")
  abline(h = seq(5, 20, 5), col = "#D9D9D9", lwd = .6)
  for (i in c(1, 2, 3)) lines(0:7, c(L[1:7, i], L[7, i]), type = "s", col = col[i], lwd = 2, lty = lt[i])
  axis(1, 0:7, (0:7)*anual, lwd = .7, tcl = -.3, cex.axis = .9); axis(2, seq(0, 20, 5), las = 1, lwd = .7, tcl = -.3, cex.axis = .9)
  mtext("Muertes por 100\npersonas-año", 2, 2, cex = .85, col = tinta); mtext("sem.", 1, .4, at = 7.35, adj = 0, cex = .75, col = tinta)
  legend(4.1, 22, rev(nom), col = rev(col), lty = rev(lt), lwd = 2, bg = "white", box.col = NA, seg.len = 2, text.col = tinta, cex = .9)
  par(mai = c(.02, 3.4, .02, 1.05)/2.54)
  plot(NA, xlim = c(0, 7), ylim = c(10.6, -.2), axes = FALSE, xlab = "", ylab = "")
  tx <- function(x, y, t, ...) text(x, y, t, xpd = NA, col = tinta, ...)
  xs <- c((1:7) - .5, 7.55); tx(xs, .3, c(paste0("Año ", 1:7), "Total*"), font = 2, cex = .9)
  segments(-3.25, .95, 7.95, .95, xpd = NA, lwd = .7)
  co <- function(x, k = 1) gsub(".", ",", formatC(x, format = "f", digits = k), fixed = TRUE)
  bl <- list(c("Muertes", 0), c("Personas-año", 0), c("Tasa por 100", 1)); y <- 1.6
  tot <- rbind(colSums(D), colSums(P), 100*colSums(D)/colSums(P))
  for (b in 1:3) { M <- list(D, P, L)[[b]]; k <- c(0, 0, 1)[b]
    tx(-3.25, y, bl[[b]][1], adj = 0, font = 2, cex = .85)
    for (i in 1:3) { points(-1.42, y, pch = 15, col = col[i], xpd = NA, cex = .9); tx(-1.3, y, nom[i], adj = 0, cex = .85)
      tx(xs, y, c(co(M[1:7, i], k), co(tot[b, i], k)), cex = .9); y <- y + .93 }
    if (b < 3) segments(-3.25, y - .4, 7.95, y - .4, xpd = NA, lwd = .4, col = "#BFBFBF"); y <- y + .15 }
}
figura("fig_colon_tasas", 11.8, 6.9, tasas)

## --- Ampliación de la curva del grupo control: escalones y censuras
z <- list(t = sf[1]$time, n = sf[1]$n.risk, m = sf[1]$n.event, cen = sf[1]$n.censor, s = 100*sf[1]$surv)
panel <- function(x0, x1, y0, paso, titulo, oculta) {
  plot(NA, xlim = c(x0, x1), ylim = c(y0, y0 + 1.85), axes = FALSE, xlab = "", ylab = "")
  abline(h = seq(ceiling(y0*2)/2, y0 + 1.85, .5), v = seq(x0, x1, paso), col = "#DDDDDD", lwd = .6)
  k <- curva(1); lines(k$t, k$s, type = "s", col = col[1], lwd = 2)
  axis(1, seq(x0, x1, paso), lwd = .7, tcl = -.3); marcas <- seq(ceiling(y0*2)/2, y0 + 1.85, .5)
  axis(2, marcas, paste0(sub(".", ",", format(marcas, nsmall = 1), fixed = TRUE), " %"), las = 1, lwd = .7, tcl = -.3, cex.axis = .9)
  mtext("Semanas desde el sorteo", 1, 1.6, col = tinta, cex = .9); mtext(titulo, 3, .35, font = 2, col = "#000099")
  i <- which(z$t > x0 & z$t < x1 & z$cen > 0); points(z$t[i], z$s[i], pch = 3, col = "#D98200", cex = 1.25, lwd = 1.7, xpd = NA)
  j <- which(z$t > x0 & z$t < x1 & z$m > 0); points(z$t[j], z$s[j], pch = 16, col = col[1], cex = .95)
  den <- z$n[j]; if (oculta) den[-1] <- "?"
  text(z$t[j], z$s[j], paste0("1 de ", den), adj = c(1.12, 1.25), col = tinta, cex = .92)
}
figura("fig_colon_km_zoom", 11.8, 5.1, function() {
  par(mfrow = c(1, 2), cex = 1, mai = c(1.35, 1.2, .55, .2)/2.54, mgp = c(2, .4, 0), xaxs = "i", yaxs = "i", col.axis = tinta, lend = 1)
  panel(0, 26, 98.2, 4, "Semanas 0 a 26", FALSE)
  panel(264, 272, 51.1, 2, "Semanas 264 a 272", TRUE)
  par(fig = c(0, 1, 0, 1), new = TRUE, mai = rep(0, 4)); plot(NA, xlim = 0:1, ylim = 0:1, axes = FALSE)
  points(c(.30, .47), rep(.035, 2), pch = c(16, 3), col = c(col[1], "#D98200"), cex = c(.95, 1.25), lwd = 1.7)
  text(c(.315, .49), rep(.035, 2), c("una muerte", "una censura: la curva no baja"), adj = c(0, .5), col = tinta, cex = .92)
})
