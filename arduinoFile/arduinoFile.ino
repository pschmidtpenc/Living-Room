const int ENA = 9;
const int IN1 = 7;
const int IN2 = 8;

void setup() {
  pinMode(ENA, OUTPUT);
  pinMode(IN1, OUTPUT);
  pinMode(IN2, OUTPUT);

  analogWrite(ENA, 0);  // Moteur arrêté au démarrage
  Serial.begin(9600);
}

void loop() {
  if (Serial.available() > 0) {
    char commande = Serial.read();

    if (commande == 'M') {
      digitalWrite(IN1, HIGH);
      digitalWrite(IN2, LOW);
      analogWrite(ENA, 210);
      Serial.println("Moteur en marche");
    } else if (commande == 'S') {
      analogWrite(ENA, 0);
      Serial.println("Moteur arrete");
    }
  }
}