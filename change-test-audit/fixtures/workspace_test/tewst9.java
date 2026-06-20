import org.springframework.transaction.annotation.Transactional;
import org.springframework.kafka.core.KafkaTemplate;

public class OrderSagaService {
    private final KafkaTemplate<String, String> kafkaTemplate;
    private final PaymentClient paymentClient;

    public OrderSagaService(KafkaTemplate<String, String> kafkaTemplate, PaymentClient paymentClient) {
        this.kafkaTemplate = kafkaTemplate;
        this.paymentClient = paymentClient;
    }

    @Transactional
    public void processPaymentAndShip(String orderId, double amount) {
        paymentClient.charge(amount);
        jdbcTemplate.update("UPDATE orders SET status=? WHERE id=?", "PAID", orderId);
        kafkaTemplate.send("shipment", orderId);
    }

    @KafkaListener(topics = "shipment")
    public void handleShipment(String orderId) {
        jdbcTemplate.update("UPDATE orders SET status=? WHERE id=?", "SHIPPED", orderId);
    }
}
