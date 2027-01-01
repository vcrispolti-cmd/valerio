"""
Data model for the "Catalogo Ragionato" section.

Kept in sync with Di_Cocco_Archivio.accdb (re-synced 2026-09: the source database was
substantially rebuilt since the first pass — Bibliografia became RiferimentiBibliografici
with the duplicated FontiBibliografiche columns removed, OpereMostre now links to a specific
exhibition venue-stop (MostraSede) rather than the exhibition as a whole, and soft-delete
(Eliminata) tracking was added across several tables).

Two kinds of fields live here:
- Access-sourced fields: named and shaped to match the source table directly.
- Website-only additions (clearly marked below): TipoOpera and Collezione/TipoCollezione
  don't exist in Access yet — they fill a gap flagged early in this project (Access has no
  work-category/section field and no structured collection/owner table). Kept as Django-side
  additions, editable from the admin, until/unless they're added to the source database too.

T_F06_RisultatiRicerca (an Access-internal cached search-results table backing one of its
own forms) is deliberately not modeled — it's UI plumbing for Access, not catalog data, and
the Django site has its own filtering (see filters.py).
"""
import re

from django.db import models
from django.utils.html import escape
from django.utils.safestring import mark_safe


class LegacyIdMixin(models.Model):
    """Carries the original Access primary key, so the import script can safely re-run
    (update_or_create keyed on legacy_id) instead of duplicating rows on every run.
    Null for records that only ever exist on the website side (the Tipo*/Collezione
    website-only additions)."""

    legacy_id = models.IntegerField(unique=True, null=True, blank=True, db_index=True)

    class Meta:
        abstract = True


class OrderedLookup(LegacyIdMixin, models.Model):
    """Base for small controlled-vocabulary tables (mirrors the Tipo_* tables in Access)."""

    nome = models.CharField(max_length=255, unique=True)
    ordine = models.PositiveIntegerField(default=0)
    attivo = models.BooleanField(default=True)
    note = models.TextField(blank=True)

    class Meta:
        abstract = True
        ordering = ["ordine", "nome"]

    def __str__(self):
        return self.nome


class TipoOpera(OrderedLookup):
    """Website-only: top-level category powering the catalog's section split. Not in Access."""

    slug = models.SlugField(max_length=50, unique=True)

    class Meta(OrderedLookup.Meta):
        verbose_name = "Tipo opera"
        verbose_name_plural = "Tipi opera (sezioni del catalogo) — solo sito"


class TipoEsposizione(LegacyIdMixin, models.Model):
    """Mirrors Access's Tipo_Esposizione (only 3 values: Personale/Collettiva/Da verificare)."""

    nome = models.CharField("Tipo esposizione", max_length=100, unique=True)
    normalizzato = models.CharField("Tipo esposizione (normalizzato)", max_length=255, blank=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "Tipo esposizione"
        verbose_name_plural = "Tipi esposizione"

    def __str__(self):
        return self.nome


class TipoImmagine(OrderedLookup):
    """Mirrors Access's Tipo_Immagine."""

    descrizione_tipo = models.CharField(max_length=255, blank=True)

    class Meta(OrderedLookup.Meta):
        verbose_name = "Tipo immagine"
        verbose_name_plural = "Tipi immagine"


class TipoFonteBibliografica(OrderedLookup):
    """Mirrors Access's Tipo_Fonte_Bibliografica (pick-list for FonteBibliografica.tipo_pubblicazione)."""

    class Meta(OrderedLookup.Meta):
        verbose_name = "Tipo fonte bibliografica"
        verbose_name_plural = "Tipi fonte bibliografica"


class TipoRiferimentoInFonte(OrderedLookup):
    """Mirrors Access's Tipo_Riferimento_in_Fonte. Not currently linked to a field on any
    other table in the source — preserved for completeness/future use."""

    class Meta(OrderedLookup.Meta):
        verbose_name = "Tipo riferimento in fonte"
        verbose_name_plural = "Tipi riferimento in fonte"


class TipoCollezione(OrderedLookup):
    """Website-only, see module docstring. Not in Access."""

    class Meta(OrderedLookup.Meta):
        verbose_name = "Tipo collezione"
        verbose_name_plural = "Tipi collezione — solo sito"


class Collezione(models.Model):
    """Website-only, see module docstring. Not in Access — Opere.Collocazione stays free text."""

    nome = models.CharField("Nome collezione", max_length=255)
    tipo = models.ForeignKey(TipoCollezione, on_delete=models.PROTECT, null=True, blank=True)
    citta = models.CharField(max_length=255, blank=True)
    paese = models.CharField(max_length=100, blank=True)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "Collezione"
        verbose_name_plural = "Collezioni — solo sito"

    def __str__(self):
        return self.nome


class Sede(LegacyIdMixin, models.Model):
    nome = models.CharField("Nome sede", max_length=255)
    istituzione = models.CharField(max_length=255, blank=True)
    citta = models.CharField(max_length=255, blank=True)
    indirizzo = models.CharField(max_length=255, blank=True)
    provincia = models.CharField(max_length=255, blank=True)
    regione = models.CharField(max_length=255, blank=True)
    paese = models.CharField(max_length=100, blank=True)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "Sede"
        verbose_name_plural = "Sedi"

    def __str__(self):
        return f"{self.nome} ({self.citta})" if self.citta else self.nome


class Mostra(LegacyIdMixin, models.Model):
    """A named exhibition (may span multiple venues via MostraSede)."""

    titolo = models.CharField("Titolo mostra", max_length=500)
    tipo_esposizione = models.ForeignKey(TipoEsposizione, on_delete=models.PROTECT, null=True, blank=True)
    curatore = models.CharField(max_length=500, blank=True)
    data_inizio = models.DateField(null=True, blank=True, help_text="Spesso non ancora compilata: vedi anno_testo.")
    data_fine = models.DateField(null=True, blank=True)
    periodo_testo = models.CharField("Periodo (testo)", max_length=255, blank=True)
    anno_testo = models.CharField("Anno (testo)", max_length=50, blank=True)
    da_verificare = models.BooleanField(default=False)
    note = models.TextField(blank=True)
    sedi = models.ManyToManyField(Sede, through="MostraSede", related_name="mostre")

    class Meta:
        ordering = ["anno_testo", "titolo"]
        verbose_name = "Mostra"
        verbose_name_plural = "Mostre"

    def __str__(self):
        return f"{self.titolo} ({self.anno_testo})" if self.anno_testo else self.titolo


class MostraSede(LegacyIdMixin, models.Model):
    """Join table: one venue-stop of an exhibition. OperaMostra links to this, not to Mostra
    directly, so the catalog can record exactly which stop of a touring show a work appeared in."""

    mostra = models.ForeignKey(Mostra, on_delete=models.CASCADE)
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT)
    data_inizio_sede = models.CharField("Data inizio (testo)", max_length=255, blank=True)
    data_fine_sede = models.CharField("Data fine (testo)", max_length=255, blank=True)
    ordine = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["ordine"]
        verbose_name = "Sede della mostra"
        verbose_name_plural = "Sedi della mostra"
        unique_together = ("mostra", "sede")

    def __str__(self):
        return f"{self.mostra} @ {self.sede}"


class FonteBibliografica(LegacyIdMixin, models.Model):
    """A publication/source — the single source of truth for author/title/publisher data."""

    tipo_fonte = models.CharField(max_length=100, blank=True)
    tipo_pubblicazione = models.ForeignKey(
        TipoFonteBibliografica, on_delete=models.PROTECT, null=True, blank=True,
    )
    autore = models.TextField(blank=True)
    curatore = models.TextField(blank=True)
    contributi = models.TextField(blank=True)
    titolo = models.TextField()
    titolo_variante = models.TextField(blank=True)
    titolo_periodico = models.CharField(max_length=255, blank=True)
    numero_periodico = models.CharField(max_length=100, blank=True)
    volume = models.CharField(max_length=100, blank=True)
    editore = models.CharField(max_length=255, blank=True)
    luogo = models.CharField(max_length=255, blank=True)
    anno = models.IntegerField(null=True, blank=True)
    data_pubblicazione = models.CharField(max_length=100, blank=True)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["autore", "anno"]
        verbose_name = "Fonte bibliografica"
        verbose_name_plural = "Fonti bibliografiche"

    def __str__(self):
        anno = f", {self.anno}" if self.anno else ""
        return f"{self.autore or self.editore} — {self.titolo}{anno}"


class Opera(LegacyIdMixin, models.Model):
    """A single work — the core catalog record."""

    numero_scheda = models.CharField(
        "Numero di scheda", max_length=100, unique=True,
        help_text="Identificativo permanente dell'opera, usato anche nell'URL pubblico.",
    )
    numero_archivio = models.CharField(
        "Numero di archivio", max_length=100, blank=True,
        help_text="Identificativo secondario/storico (campo 'Numero_Archivio' in Access) — "
        "non usato come chiave pubblica: su alcune schede non coincide col numero di scheda "
        "(es. manca l'indicazione dell'anno), discrepanza presente già nella fonte.",
    )
    titolo = models.TextField()
    tipo_opera = models.ForeignKey(
        TipoOpera, on_delete=models.PROTECT, related_name="opere",
        help_text="Sezione del catalogo — dal campo 'Categoria' di Access (da Di_Cocco_Archivio_v15.accdb in poi).",
    )

    anno_testo = models.CharField("Anno (testo)", max_length=50, blank=True, help_text="Es. \"1965 ca.\"")
    anno_inizio = models.PositiveIntegerField(
        null=True, blank=True, db_index=True,
        help_text="Campo solo sito (Access ha solo 'Anno' come testo libero) — usato per il filtro per anno.",
    )
    anno_fine = models.PositiveIntegerField(null=True, blank=True)

    tecnica = models.TextField(blank=True)
    supporto = models.CharField(max_length=255, blank=True)

    altezza = models.FloatField(null=True, blank=True)
    larghezza = models.FloatField(null=True, blank=True)
    profondita = models.FloatField(null=True, blank=True)
    diametro = models.FloatField(null=True, blank=True)
    unita_misura = models.CharField(max_length=20, blank=True)
    dimensioni_note = models.TextField(blank=True)

    firma = models.TextField(blank=True)
    iscrizioni = models.TextField(blank=True)
    stato_conservazione = models.CharField(max_length=255, blank=True)

    collezione = models.ForeignKey(
        Collezione, on_delete=models.SET_NULL, null=True, blank=True, related_name="opere",
        help_text="Campo solo sito — Access ha solo il testo libero 'collocazione'.",
    )
    collocazione = models.TextField(blank=True)
    provenienza = models.TextField(blank=True)
    collezione_provenienza = models.TextField(
        "Collezione (provenienza)", blank=True,
        help_text="Campo 'Collezione' di Access: una collezione per cui l'opera è passata in "
        "precedenza, distinta da 'collocazione' (sede attuale). Confluisce in 'Provenienza' "
        "in fase di esportazione verso il sito.",
    )
    acquisizioni_prestiti = models.TextField(
        "Acquisizioni e prestiti", blank=True,
        help_text="Storia di proprietà (acquisizioni, passaggi, prestiti) — dal campo "
        "'Acquisizioni_e_prestiti' di Access.",
    )
    aste = models.TextField(blank=True, help_text="Passaggi in asta dell'opera (campo 'Aste' di Access).")
    note = models.TextField(blank=True)

    # Campi specifici arti applicate (Access: Descrizione, Autore, Disegno, Esecuzione,
    # Commissione) — valorizzati solo per le opere con tipo_opera "Arte applicata".
    descrizione = models.TextField(blank=True)
    autore = models.CharField(max_length=255, blank=True)
    disegno = models.CharField(max_length=255, blank=True)
    esecuzione = models.CharField(max_length=255, blank=True)
    commissione = models.CharField(max_length=255, blank=True)

    # Campi specifici cinema (Access: Film, Regista, Produzione, Ruolo) — ancora senza opere
    # classificate come "Cinema" al momento dell'introduzione di questi campi.
    film = models.CharField(max_length=255, blank=True)
    regista = models.CharField(max_length=255, blank=True)
    produzione = models.CharField(max_length=255, blank=True)
    ruolo = models.CharField("Ruolo di Di Cocco", max_length=255, blank=True)

    pubblicata = models.BooleanField(
        default=False,
        help_text="Solo le opere pubblicate compaiono sul sito pubblico.",
    )

    mostre_sedi = models.ManyToManyField(MostraSede, through="OperaMostra", related_name="opere")
    fonti = models.ManyToManyField(FonteBibliografica, through="RiferimentoBibliografico", related_name="opere")

    class Meta:
        ordering = ["anno_testo", "numero_scheda"]
        verbose_name = "Opera"
        verbose_name_plural = "Opere"

    def __str__(self):
        return f"{self.numero_scheda} — {self.titolo}"

    @property
    def numero_pubblico(self):
        """Public display/URL identifier. Falls back to numero_archivio for the rare
        numero_scheda collisions (currently just one pair: two different works on the two
        sides of the same physical sheet) that import_access.py disambiguates with a
        "-DUP<legacy_id>" suffix for database uniqueness — that suffix is an internal
        bookkeeping detail and must never leak into what a reader sees."""
        if re.search(r"-DUP\d+$", self.numero_scheda):
            return self.numero_archivio
        return self.numero_scheda

    @property
    def immagini_con_file(self):
        """Images that actually have a file attached — many imported Immagine rows don't yet
        (the Access file only records the original filename/path, not the file itself)."""
        return self.immagini.exclude(file="")

    @property
    def immagine_principale(self):
        """Prefer the recto image as the lead/thumbnail shot — falls back to whatever's
        first if there's no image explicitly typed as recto (e.g. sculpture with only a
        single general view)."""
        con_file = list(self.immagini_con_file)
        for img in con_file:
            if img.tipo_immagine and "recto" in img.tipo_immagine.nome.lower():
                return img
        return con_file[0] if con_file else None

    @property
    def dimensioni_display(self):
        parts = [v for v in (self.altezza, self.larghezza, self.profondita) if v]
        if not parts:
            return self.dimensioni_note
        dims = " x ".join(str(v).rstrip("0").rstrip(".") if "." in str(v) else str(v) for v in parts)
        unit = self.unita_misura or "cm"
        return f"{unit} {dims}"


class Immagine(LegacyIdMixin, models.Model):
    opera = models.ForeignKey(Opera, on_delete=models.CASCADE, related_name="immagini")
    tipo_immagine = models.ForeignKey(TipoImmagine, on_delete=models.PROTECT, null=True, blank=True)
    file = models.ImageField(
        upload_to="opere/%Y/", blank=True,
        help_text="La cartella immagini di Access non è dentro il file .accdb — questo campo "
        "resta vuoto finché il file corrispondente non viene individuato e collegato.",
    )
    nome_file = models.CharField(max_length=255, blank=True, help_text="Nome file originale (riferimento di importazione).")
    percorso_relativo = models.CharField(max_length=255, blank=True, help_text="Percorso originale in Access (riferimento di importazione).")
    segni_particolari = models.TextField(blank=True)
    stato_verifica = models.CharField(max_length=100, blank=True)
    descrizione = models.TextField(blank=True)
    note = models.TextField(blank=True)
    ordine_visualizzazione = models.PositiveIntegerField(default=0)

    eliminata = models.BooleanField(default=False)
    data_eliminazione = models.DateTimeField(null=True, blank=True)
    eliminata_da = models.CharField(max_length=255, blank=True)
    motivo_eliminazione = models.TextField(blank=True)

    class Meta:
        ordering = ["ordine_visualizzazione", "id"]
        verbose_name = "Immagine"
        verbose_name_plural = "Immagini"

    def __str__(self):
        return f"Immagine {self.ordine_visualizzazione} — {self.opera.numero_scheda}"


class OperaMostra(LegacyIdMixin, models.Model):
    """Join table: which works were shown at which exhibition venue-stop."""

    opera = models.ForeignKey(Opera, on_delete=models.CASCADE)
    mostra_sede = models.ForeignKey(
        MostraSede, on_delete=models.CASCADE, verbose_name="Sede della mostra",
    )
    collocazione_in_fonte = models.TextField(blank=True)
    numero_catalogo = models.CharField(max_length=100, blank=True)
    titolo_alternativo = models.TextField(blank=True)
    da_verificare = models.BooleanField(default=False)
    note = models.TextField(blank=True)

    eliminata = models.BooleanField(default=False)
    data_eliminazione = models.DateTimeField(null=True, blank=True)
    motivo_eliminazione = models.TextField(blank=True)

    class Meta:
        ordering = ["mostra_sede"]
        verbose_name = "Opera in mostra"
        verbose_name_plural = "Opere in mostra"
        # No unique_together on (opera, mostra_sede) — the real data has a couple of
        # legitimate cases of the same work appearing twice at one venue-stop.

    def __str__(self):
        return f"{self.opera.numero_scheda} @ {self.mostra_sede}"

    @property
    def esposizione_html(self):
        """'1984, <em>Titolo mostra</em>, Sede, Città;' — the committee's corrected reference
        format (built in Python for the same reason as citazione_html: exact punctuation with
        no template-whitespace artifacts). Catalog numbers and curator names are deliberately
        left out — the reference scheda doesn't show them in this list."""
        mostra = self.mostra_sede.mostra
        sede = self.mostra_sede.sede
        segments = []
        if mostra.anno_testo:
            segments.append(escape(mostra.anno_testo))
        segments.append(f"<em>{escape(mostra.titolo)}</em>")
        luogo = [p for p in (escape(sede.nome), escape(sede.citta)) if p]
        if luogo:
            segments.append(", ".join(luogo))
        return mark_safe(", ".join(segments) + ";")


class RiferimentoBibliografico(LegacyIdMixin, models.Model):
    """Work-specific citation (Access: RiferimentiBibliografici). Author/title/publisher data
    lives only on FonteBibliografica — this table deliberately does not repeat it."""

    opera = models.ForeignKey(Opera, on_delete=models.CASCADE, related_name="bibliografia")
    fonte = models.ForeignKey(FonteBibliografica, on_delete=models.PROTECT, related_name="citazioni")
    nome_opera_citata = models.CharField(
        max_length=500, blank=True,
        help_text="Se la fonte cita l'opera con un titolo diverso da quello corrente.",
    )
    pagina = models.CharField(max_length=100, blank=True)
    tavola = models.CharField(max_length=100, blank=True)
    numero_riproduzione = models.CharField(max_length=100, blank=True)
    riprodotta = models.BooleanField(
        "Opera riprodotta in questa fonte", default=False,
        help_text="Spunta se la fonte riproduce l'opera ma non è registrato un numero di "
        "tavola/riproduzione specifico (compare comunque \"ripr.\" davanti al numero di "
        "pagina). Se tavola o numero di riproduzione sono compilati, \"ripr.\" compare "
        "comunque: questo campo serve solo per i casi senza uno di quei due numeri.",
    )
    sala = models.CharField(max_length=255, blank=True)
    note = models.TextField(blank=True)
    da_verificare = models.BooleanField(default=False)

    eliminata = models.BooleanField(default=False)
    data_eliminazione = models.DateTimeField(null=True, blank=True)
    motivo_eliminazione = models.TextField(blank=True)

    class Meta:
        ordering = ["fonte"]
        verbose_name = "Riferimento bibliografico"
        verbose_name_plural = "Riferimenti bibliografici"
        # No unique_together on (opera, fonte) — the real data legitimately cites the same
        # source multiple times for the same work (different pages/plates): 93 of 254
        # distinct (opera, fonte) pairs have more than one citation row.

    def __str__(self):
        return f"{self.opera.numero_scheda} — {self.fonte}"

    @property
    def citazione_html(self):
        """Full citation line, built in Python (not the template) so punctuation between an
        arbitrary subset of present/absent fields is always exactly right.

        Format reverse-engineered from the committee's corrected reference text (10 citations
        for opera 1917 pc280, Nov. 2026 — see Commenti_database.pdf / the project chat):
        - Exhibition-catalog entries lead with the (italic) title, not an author: "<title>,
          catalogo della mostra, a cura di X, <free-text 'con testi/note di...'>, Editore,
          Luogo Anno, ripr. n. N[, p. P];"
        - Periodical articles: "Autore, <title>, in «Rivista»[, n. N][, Luogo], data[, ripr.]
          p. P;" — the periodical name takes « » guillemets, not italics, and the "Luogo Anno"
          no-comma rule only applies to books; periodicals use "Luogo, data" (comma).
        - Edited-volume-as-whole: "Curatore (a cura di), <title>, Editore, Luogo Anno, ripr.
          p. P;"
        - "ripr." (riprodotto) prefixes the locator whenever tavola/numero_riproduzione is set,
          OR when the 'riprodotta' flag is set by hand — 4 of the 10 reference citations show
          "ripr. p. X" with no separate tavola/reproduction number at all (while 2 others show
          a plain "p. X" with no "ripr."), so this genuinely isn't derivable from any other
          field; it has to be recorded per citation.
        - pagina/tavola/numero_riproduzione are used as-is, with NO prefix added here: in the
          real data they already carry their own label text ("p. 128", "tav. n. 3", "n. 192"
          — confirmed across 348 real citations, e.g. 189/194 pagina values already start
          with "p."/"pp."). Adding "p. "/"n. "/"tav. n." again here produced doubled text like
          "ripr. n. n. 1" the first time this was checked against the real import.
        - `note` is deliberately NOT rendered here — in the real data it mixes genuinely
          public annotations ("(copertina)") with internal archive housekeeping text (e.g.
          "Riassegnato da ID_Fonte 97 alla fonte canonica ID_Fonte 3 durante la pulizia
          M178."), and there's no reliable field to tell which is which.
        """
        f = self.fonte
        is_periodico = bool(f.titolo_periodico)
        is_catalogo_mostra = "mostra" in (f.tipo_fonte or "").lower() or (
            f.tipo_pubblicazione and "mostra" in f.tipo_pubblicazione.nome.lower()
        )

        segments = []
        lead = ""
        if f.autore:
            lead = escape(f.autore)
        elif f.curatore and not is_catalogo_mostra:
            lead = f"{escape(f.curatore)} (a cura di)"

        # titolo_variante is deliberately not shown: the only real case of it turned out
        # to be the same source title entered twice with different word order/punctuation
        # (confirmed against the committee's reference — see ID_Fonte=2 fix), not a
        # genuine "also cited as" annotation worth surfacing publicly.
        titolo = f"<em>{escape(f.titolo)}</em>"
        segments.append(f"{lead}, {titolo}" if lead else titolo)

        if is_catalogo_mostra:
            segments.append("catalogo della mostra")
            if f.curatore:
                segments.append(f"a cura di {escape(f.curatore)}")
        if f.contributi:
            contributi = f.contributi
            # Sometimes a bare "; "-separated name list (needs a lead-in phrase added),
            # sometimes already a full phrase ("prefazione di X", "Appendici di Y e Z") —
            # the two patterns are reliably told apart by whether "; " appears at all.
            if "; " in contributi:
                nomi = ", ".join(p.strip() for p in contributi.split(";") if p.strip())
                contributi = f"con testi di {nomi}"
            segments.append(escape(contributi))

        if is_periodico:
            segments.append(f"in «{escape(f.titolo_periodico)}»")
            # volume/numero_periodico are inconsistently pre-labeled in the real data (e.g.
            # numero_periodico "n. 223", or "anno XVIII, n. 1" with volume left blank) — add
            # "n. "/"anno " only when the value doesn't already read as labeled.
            volume_numero = []
            if f.volume:
                v = f.volume
                volume_numero.append(escape(v if re.match(r"^(anno|vol\.)", v, re.I) else f"anno {v}"))
            if f.numero_periodico:
                n = f.numero_periodico
                volume_numero.append(escape(n if re.match(r"^(n\.|anno)", n, re.I) else f"n. {n}"))
            if volume_numero:
                segments.append(", ".join(volume_numero))
            if f.luogo:
                segments.append(escape(f.luogo))
            data = f.data_pubblicazione or (str(f.anno) if f.anno else "")
            if data:
                segments.append(escape(data))
        else:
            if f.editore:
                segments.append(escape(f.editore))
            luogo_anno = " ".join(p for p in (f.luogo, str(f.anno) if f.anno else "") if p)
            if luogo_anno:
                segments.append(escape(luogo_anno))

        citazione = ", ".join(segments)

        # pagina/tavola/numero_riproduzione already carry their own label text in the real
        # data ("p. 128", "tav. n. 3", "n. 192") — Access stores them pre-formatted, not as
        # bare numbers, so nothing here adds a prefix on top of them.
        locatore = []
        riprodotta = self.riprodotta
        if self.tavola:
            locatore.append(escape(self.tavola))
            riprodotta = True
        elif self.numero_riproduzione:
            locatore.append(escape(self.numero_riproduzione))
            riprodotta = True
        if self.pagina:
            locatore.append(escape(self.pagina))
        if self.sala:
            locatore.append(f"sala {escape(self.sala)}")
        # From Di_Cocco_Archivio_v15.accdb on, some tavola/numero_riproduzione values already
        # come with "ripr." baked in by the archive itself (e.g. "ripr. n. 192") — prepending
        # it again produced "ripr. ripr. n. 192" the first time this was checked against the
        # new data, the same class of bug Bedarida flagged for the previous "ripr. n. n."
        # double-prefix, just from a different source this time.
        if locatore and riprodotta and not re.match(r"^ripr\.?\s", locatore[0], re.I):
            locatore[0] = f"ripr. {locatore[0]}"
        if locatore:
            citazione += ", " + ", ".join(locatore)

        if self.nome_opera_citata:
            citazione += f', cit. come "{escape(self.nome_opera_citata)}"'

        # self.note is deliberately NOT auto-appended here: in the real data it mixes
        # genuinely public annotations ("(copertina)") with internal archive housekeeping
        # ("Riassegnato da ID_Fonte 97 alla fonte canonica ID_Fonte 3 durante la pulizia
        # M178.") with no reliable way to tell them apart automatically — each one needs a
        # curatorial look before it's safe to publish.
        citazione += ";"
        return mark_safe(citazione)
