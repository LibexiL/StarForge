package com.libexil.starforge.core

import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

/**
 * The standard SGP4 orbit model for low orbits (period under 225 minutes), WGS-72, following
 * Vallado et al., "Revisiting Spacetrack Report #3". tests/ checks it against the reference library.
 */
class Sgp4(line1: String, line2: String) {
    val epoch: Double
    private val ecco: Double
    private val argpo: Double
    private val inclo: Double
    private val mo: Double
    private val nodeo: Double
    private val bstar: Double
    private val no: Double
    private val isimp: Boolean
    private val con41: Double
    private val cosio: Double
    private val sinio: Double
    private val x1mth2: Double
    private val x7thm1: Double
    private val eta: Double
    private val cc1: Double
    private val cc4: Double
    private val cc5: Double
    private val mdot: Double
    private val argpdot: Double
    private val nodedot: Double
    private val nodecf: Double
    private val omgcof: Double
    private val xmcof: Double
    private val t2cof: Double
    private val xlcof: Double
    private val aycof: Double
    private val delmo: Double
    private val sinmao: Double
    private var d2 = 0.0
    private var d3 = 0.0
    private var d4 = 0.0
    private var t3cof = 0.0
    private var t4cof = 0.0
    private var t5cof = 0.0

    init {
        val yy = line1.substring(18, 20).trim().toInt()
        val year = if (yy < 57) 2000 + yy else 1900 + yy
        epoch = java.time.LocalDate.of(year, 1, 1).toEpochDay() * 86400.0 + (line1.substring(20, 32).trim().toDouble() - 1) * 86400
        val mant = line1.substring(53, 59).trim()
        val sign = if (mant.startsWith("-")) -1 else 1
        bstar = sign * ("0." + mant.trimStart('-', '+', ' ')).toDouble() * 10.0.pow(line1.substring(59, 61).trim().toInt())
        val d2r = Math.PI / 180
        inclo = line2.substring(8, 16).trim().toDouble() * d2r
        nodeo = line2.substring(17, 25).trim().toDouble() * d2r
        ecco = ("0." + line2.substring(26, 33).trim()).toDouble()
        argpo = line2.substring(34, 42).trim().toDouble() * d2r
        mo = line2.substring(43, 51).trim().toDouble() * d2r
        val kozai = line2.substring(52, 63).trim().toDouble() * 2 * Math.PI / 1440
        require(2 * Math.PI / kozai < 225) { "only low orbits are supported" }

        val omeosq = 1 - ecco * ecco
        val rteosq = sqrt(omeosq)
        cosio = cos(inclo)
        val cosio2 = cosio * cosio
        val ak = (XKE / kozai).pow(X2O3)
        val d1 = 0.75 * J2 * (3 * cosio2 - 1) / (rteosq * omeosq)
        var del = d1 / (ak * ak)
        val adel = ak * (1 - del * del - del * (1.0 / 3 + 134 * del * del / 81))
        del = d1 / (adel * adel)
        no = kozai / (1 + del)
        val ao = (XKE / no).pow(X2O3)
        sinio = sin(inclo)
        val po = ao * omeosq
        val con42 = 1 - 5 * cosio2
        con41 = -con42 - cosio2 - cosio2
        val rp = ao * (1 - ecco)

        isimp = rp < 220 / RE + 1
        var sfour = 78 / RE + 1
        var qzms24 = ((120.0 - 78) / RE).pow(4)
        val perige = (rp - 1) * RE
        if (perige < 156) {
            sfour = if (perige < 98) 20.0 else perige - 78
            qzms24 = ((120 - sfour) / RE).pow(4)
            sfour = sfour / RE + 1
        }
        val pinvsq = 1 / (po * po)
        val tsi = 1 / (ao - sfour)
        eta = ao * ecco * tsi
        val etasq = eta * eta
        val eeta = ecco * eta
        val psisq = abs(1 - etasq)
        val coef = qzms24 * tsi.pow(4)
        val coef1 = coef / psisq.pow(3.5)
        val cc2 = coef1 * no * (ao * (1 + 1.5 * etasq + eeta * (4 + etasq)) +
            0.375 * J2 * tsi / psisq * con41 * (8 + 3 * etasq * (8 + etasq)))
        cc1 = bstar * cc2
        val cc3 = if (ecco > 1.0e-4) -2 * coef * tsi * J3OJ2 * no * sinio / ecco else 0.0
        x1mth2 = 1 - cosio2
        cc4 = 2 * no * coef1 * ao * omeosq * (eta * (2 + 0.5 * etasq) + ecco * (0.5 + 2 * etasq) -
            J2 * tsi / (ao * psisq) * (-3 * con41 * (1 - 2 * eeta + etasq * (1.5 - 0.5 * eeta)) +
                0.75 * x1mth2 * (2 * etasq - eeta * (1 + etasq)) * cos(2 * argpo)))
        cc5 = 2 * coef1 * ao * omeosq * (1 + 2.75 * (etasq + eeta) + eeta * etasq)
        val cosio4 = cosio2 * cosio2
        val temp1 = 1.5 * J2 * pinvsq * no
        val temp2 = 0.5 * temp1 * J2 * pinvsq
        val temp3 = -0.46875 * J4 * pinvsq * pinvsq * no
        mdot = no + 0.5 * temp1 * rteosq * con41 + 0.0625 * temp2 * rteosq * (13 - 78 * cosio2 + 137 * cosio4)
        argpdot = -0.5 * temp1 * con42 + 0.0625 * temp2 * (7 - 114 * cosio2 + 395 * cosio4) + temp3 * (3 - 36 * cosio2 + 49 * cosio4)
        val xhdot1 = -temp1 * cosio
        nodedot = xhdot1 + (0.5 * temp2 * (4 - 19 * cosio2) + 2 * temp3 * (3 - 7 * cosio2)) * cosio
        omgcof = bstar * cc3 * cos(argpo)
        xmcof = if (ecco > 1.0e-4) -X2O3 * coef * bstar / eeta else 0.0
        nodecf = 3.5 * omeosq * xhdot1 * cc1
        t2cof = 1.5 * cc1
        xlcof = -0.25 * J3OJ2 * sinio * (3 + 5 * cosio) / (if (abs(cosio + 1) > 1.5e-12) 1 + cosio else 1.5e-12)
        aycof = -0.5 * J3OJ2 * sinio
        delmo = (1 + eta * cos(mo)).pow(3)
        sinmao = sin(mo)
        x7thm1 = 7 * cosio2 - 1
        if (!isimp) {
            val c1sq = cc1 * cc1
            d2 = 4 * ao * tsi * c1sq
            val temp = d2 * tsi * cc1 / 3
            d3 = (17 * ao + sfour) * temp
            d4 = 0.5 * temp * ao * tsi * (221 * ao + 31 * sfour) * cc1
            t3cof = d2 + 2 * c1sq
            t4cof = 0.25 * (3 * d3 + cc1 * (12 * d2 + 10 * c1sq))
            t5cof = 0.2 * (3 * d4 + 12 * cc1 * d3 + 6 * d2 * d2 + 15 * c1sq * (2 * d2 + c1sq))
        }
    }

    /** Position in km (TEME) at a unix time, or null when the orbit has decayed. */
    fun position(time: Double): DoubleArray? {
        val t = (time - epoch) / 60
        val xmdf = mo + mdot * t
        val argpdf = argpo + argpdot * t
        val t2 = t * t
        var argpm = argpdf
        var mm = xmdf
        val nodem = nodeo + nodedot * t + nodecf * t2
        var tempa = 1 - cc1 * t
        var tempe = bstar * cc4 * t
        var templ = t2cof * t2
        if (!isimp) {
            val temp = omgcof * t + xmcof * ((1 + eta * cos(xmdf)).pow(3) - delmo)
            mm = xmdf + temp
            argpm = argpdf - temp
            val t3 = t2 * t
            val t4 = t3 * t
            tempa = tempa - d2 * t2 - d3 * t3 - d4 * t4
            tempe += bstar * cc5 * (sin(mm) - sinmao)
            templ += t3cof * t3 + t4 * (t4cof + t * t5cof)
        }
        val am = (XKE / no).pow(X2O3) * tempa * tempa
        var em = ecco - tempe
        if (em >= 1 || em < -0.001) return null
        if (em < 1.0e-6) em = 1.0e-6
        mm += no * templ
        val axnl = em * cos(argpm)
        var temp = 1 / (am * (1 - em * em))
        val aynl = em * sin(argpm) + temp * aycof
        val xl = mm + argpm + nodem + temp * xlcof * axnl
        val u = (xl - nodem) % (2 * Math.PI)
        var eo1 = u
        var step = 9999.9
        var k = 0
        while (abs(step) >= 1.0e-12 && k++ < 10) {
            val s = sin(eo1); val c = cos(eo1)
            step = (u - aynl * c + axnl * s - eo1) / (1 - c * axnl - s * aynl)
            if (abs(step) >= 0.95) step = if (step > 0) 0.95 else -0.95
            eo1 += step
        }
        val s1 = sin(eo1); val c1 = cos(eo1)
        val ecose = axnl * c1 + aynl * s1
        val esine = axnl * s1 - aynl * c1
        val el2 = axnl * axnl + aynl * aynl
        val pl = am * (1 - el2)
        if (pl < 0) return null
        val rl = am * (1 - ecose)
        val betal = sqrt(1 - el2)
        temp = esine / (1 + betal)
        val sinu = am / rl * (s1 - aynl - axnl * temp)
        val cosu = am / rl * (c1 - axnl + aynl * temp)
        var su = atan2(sinu, cosu)
        val sin2u = (cosu + cosu) * sinu
        val cos2u = 1 - 2 * sinu * sinu
        val temp1 = 0.5 * J2 / pl
        val temp2 = temp1 / pl
        val mrt = rl * (1 - 1.5 * temp2 * betal * con41) + 0.5 * temp1 * x1mth2 * cos2u
        su -= 0.25 * temp2 * x7thm1 * sin2u
        val xnode = nodem + 1.5 * temp2 * cosio * sin2u
        val xinc = inclo + 1.5 * temp2 * cosio * sinio * cos2u
        if (mrt < 1) return null
        val snod = sin(xnode); val cnod = cos(xnode)
        val ci = cos(xinc)
        val r = mrt * RE
        return doubleArrayOf(r * (-snod * ci * sin(su) + cnod * cos(su)), r * (cnod * ci * sin(su) + snod * cos(su)), r * sin(xinc) * sin(su))
    }

    companion object {
        private const val RE = 6378.135
        private const val MU = 398600.8
        private val XKE = 60 / sqrt(RE * RE * RE / MU)
        private const val J2 = 0.001082616
        private const val J3OJ2 = -0.00000253881 / J2
        private const val J4 = -0.00000165597
        private const val X2O3 = 2.0 / 3.0

        /** Pulls the two lines out of a download, refusing anything damaged. */
        fun parseTle(text: String): Pair<String, String> {
            val lines = text.lines().map { it.trimEnd() }
            val one = lines.firstOrNull { it.startsWith("1 ") } ?: ""
            val two = lines.firstOrNull { it.startsWith("2 ") } ?: ""
            for (l in listOf(one, two)) {
                require(l.length == 69) { "no orbit data in the answer" }
                val sum = l.substring(0, 68).sumOf { c -> if (c.isDigit()) c - '0' else if (c == '-') 1 else 0 }
                require(sum % 10 == l[68] - '0') { "orbit data failed its checksum" }
            }
            return one to two
        }
    }
}
