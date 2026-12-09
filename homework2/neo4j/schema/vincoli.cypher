// Vincoli di unicita' sulle chiavi: uno per label. Ognuno crea anche un indice sulla chiave,
// usato da MERGE durante l'import e dalle query per trovare il nodo di partenza (NodeUniqueIndexSeek).
// Li crea anche lo script di import; qui sono raccolti per la consegna.
CREATE CONSTRAINT cella_h3 IF NOT EXISTS FOR (c:Cella) REQUIRE c.h3 IS UNIQUE;
CREATE CONSTRAINT pixel_id IF NOT EXISTS FOR (p:Pixel) REQUIRE p.id IS UNIQUE;
CREATE CONSTRAINT osservazione_id IF NOT EXISTS FOR (o:Osservazione) REQUIRE o.id IS UNIQUE;
CREATE CONSTRAINT sforzo_id IF NOT EXISTS FOR (f:Sforzo) REQUIRE f.id IS UNIQUE;
CREATE CONSTRAINT zona_id IF NOT EXISTS FOR (z:ZonaTuristica) REQUIRE z.id IS UNIQUE;
CREATE CONSTRAINT regione_id IF NOT EXISTS FOR (r:RegioneTurismo) REQUIRE r.id IS UNIQUE;
CREATE CONSTRAINT visite_id IF NOT EXISTS FOR (v:Visite) REQUIRE v.id IS UNIQUE;
CREATE CONSTRAINT notti_id IF NOT EXISTS FOR (n:Notti) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT stazione_id IF NOT EXISTS FOR (s:Stazione) REQUIRE s.id IS UNIQUE;
CREATE CONSTRAINT misura_id IF NOT EXISTS FOR (m:Misura) REQUIRE m.id IS UNIQUE;
CREATE CONSTRAINT sostanza_id IF NOT EXISTS FOR (x:Sostanza) REQUIRE x.id IS UNIQUE;
