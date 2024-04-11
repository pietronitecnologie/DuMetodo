from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
# Create your models here.
''' 
+---------------+--------------+------+-----+---------+----------------+
| Field         | Type         | Null | Key | Default | Extra          |
+---------------+--------------+------+-----+---------+----------------+
| id            | double       | NO   | PRI | NULL    | auto_increment |
| Per_rif       | varchar(10)  | YES  | MUL | NULL    |                |
| Ser_num       | varchar(15)  | YES  |     | NULL    |                |
| Ord_num       | varchar(15)  | NO   | MUL | NULL    |                |
| Appendice     | varchar(15)  | YES  |     | NULL    |                |
| Row_num       | int(11)      | NO   |     | NULL    |                |
| Reg_date      | date         | NO   |     | NULL    |                |
| Cons_date     | date         | YES  | MUL | NULL    |                |
| Cod_art       | varchar(50)  | NO   |     | NULL    |                |
| Variante      | varchar(15)  | YES  |     | NULL    |                |
| Quant         | double       | NO   |     | NULL    |                |
| Prezzo        | varchar(10)  | YES  |     | NULL    |                |
| Sc_1          | varchar(10)  | YES  |     | NULL    |                |
| Sc_2          | varchar(10)  | YES  |     | NULL    |                |
| Sc_3          | varchar(10)  | YES  |     | NULL    |                |
| Sc_4          | varchar(10)  | YES  |     | NULL    |                |
| Sc_5          | varchar(10)  | YES  |     | NULL    |                |
| Sc_uni        | varchar(10)  | YES  |     | NULL    |                |
| Prezzo_fin    | varchar(10)  | YES  |     | NULL    |                |
| Arr_date      | varchar(12)  | NO   |     | NULL    |                |
| Status        | varchar(15)  | NO   |     | NULL    |                |
| cons_geko     | varchar(10)  | YES  |     | NULL    |                |
| note          | varchar(500) | YES  |     | NULL    |                |
| autnote       | varchar(40)  | YES  |     | NULL    |                |
| notedmg       | varchar(300) | YES  |     | NULL    |                |
| autdmg        | varchar(40)  | YES  |     | NULL    |                |
| rif_magazzino | varchar(5)   | YES  |     | NULL    |                |
| rif_serie     | varchar(10)  | YES  |     | NULL    |                |
| cliente       | varchar(10)  | YES  |     | NULL    |                |
| manca         | int(11)      | NO   |     | 0       |                |
| scorta        | int(11)      | NO   |     | 0       |                |
| cl            | int(11)      | NO   |     | 0       |                |
+---------------+--------------+------+-----+---------+----------------+
'''

class gekoSAS_orders(models.Model):
    Per_rif = models.CharField(_("Anno Riferimento"), max_length=10, null=True, blank=True)
    Ser_num = models.CharField(_("Serial Number"), max_length=15, null=True, blank=True)
    Ord_num = models.CharField(_("Order Number"), max_length=15)
    Appendice = models.CharField(_("Code"), max_length=15, null=True, blank=True)
    Row_num = models.IntegerField(_("Numero Riga"), null=True, blank=True)
    Reg_date= models.DateField(_("Data Registrazione"), auto_now=False, auto_now_add=False)
    Cons_date= models.DateField(_("Data Consegna"),auto_now=False, auto_now_add=False, null=True, blank=True)
    Cod_art = models.CharField(_(""), max_length=50, null=True, blank=True)
    Variante = models.CharField(_(""), max_length=15, null=True, blank=True)
    Quant = models.FloatField(_("Quantita"), null=True, blank=True)
    Prezzo = models.CharField(_(""), max_length=10, null=True, blank=True)
    Sc_1 = models.CharField(_(""), max_length=10, null=True, blank=True)
    Sc_2 = models.CharField(_(""), max_length=10, null=True, blank=True)
    Sc_3 = models.CharField(_(""), max_length=10, null=True, blank=True)
    Sc_4 = models.CharField(_(""), max_length=10, null=True, blank=True)
    Sc_5 = models.CharField(_(""), max_length=10, null=True, blank=True)
    Sc_uni = models.CharField(_(""), max_length=10, null=True, blank=True)
    Prezzo_fin = models.CharField(_(""), max_length=10, null=True, blank=True)
    Arr_date = models.CharField(_(""), max_length=12, null=True, blank=True)
    Status = models.CharField(_(""), max_length=15, null=True, blank=True)
    cons_geko = models.CharField(_(""), max_length=10, null=True, blank=True)
    note = models.TextField(_(""), null=True, blank=True)
    autnote = models.CharField(_(""), max_length=40, null=True, blank=True)
    notedmg = models.TextField(_(""), null=True, blank=True)
    autdmg = models.CharField(_(""), max_length=40, null=True, blank=True)
    rif_magazzino = models.CharField(_(""), max_length=5, null=True, blank=True)
    rif_serie = models.CharField(_(""), max_length=10, null=True, blank=True)
    cliente = models.CharField(_(""), max_length=10, null=True, blank=True)
    manca = models.IntegerField(_(""), null=True, blank=True)
    scorta = models.IntegerField(_(""), null=True, blank=True)
    cl = models.IntegerField(_(""),  null=True, blank=True)

    class Meta:
        verbose_name = _("gekoSAS_orders")
        verbose_name_plural = _("gekoSAS_orders")
        app_label = 'Reports'


    def __str__(self):
        return self.Ord_num or ''


    def get_absolute_url(self):
        return reverse("gekoSAS_orders_details", kwargs={"pk": self.pk})