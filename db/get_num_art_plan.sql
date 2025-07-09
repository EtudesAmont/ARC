select
	 mouv.CDLG as "numéro ligne de commande", -- numéro ligne de commande
	 mouv.CDNO as "numéro de commande client", -- numéro de commande
	 mouv.REF as "numéro article", -- numéro article
	 mouv.COG_PLAN as "numéro plan"
from dbo.MOUV as mouv
where mouv.DOS = 1
and mouv.TICOD = 'F'
--and mouv.PICOD = 2	--actif en commande
and mouv.CDNO=%s
order by mouv.CDLG