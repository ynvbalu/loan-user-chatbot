package com.loan;

import com.loan.entity.WriteReceipt;
import com.loan.repository.WriteReceiptRepository;
import jakarta.persistence.EntityManager;
import java.time.Instant;
import org.springframework.transaction.annotation.Propagation;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.http.MediaType.APPLICATION_JSON;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@Transactional
class LoanApiTest {
    private MockMvc api;
    private static final String LOANS = "/api/loans";
    private static final String LOAN = """
            {"loanNumber":"%s","amount":2500,"interestRate":4.5,"term":12,
             "startDate":"%s","status":"ACTIVE","userId":1}
            """;

    @BeforeEach
    void setup(@Autowired WebApplicationContext context) {
        api = MockMvcBuilders.webAppContextSetup(context).build();
    }

    @Test
    void acceptsBrowserDatesAndPreservesTimestamps() throws Exception {
        api.perform(post(LOANS).contentType(APPLICATION_JSON).content(LOAN.formatted("Demo-100", "2026-01-01")))
                .andExpect(status().isOk()).andExpect(jsonPath("$.loanNumber").value("Demo-100"))
                .andExpect(jsonPath("$.startDate").value("2026-01-01T00:00:00"));
        api.perform(put(LOANS + "/1").contentType(APPLICATION_JSON)
                        .content(LOAN.formatted("Demo-200", "2026-02-01T12:30:45")))
                .andExpect(status().isOk());
        api.perform(get(LOANS + "/1")).andExpect(jsonPath("$.loanNumber").value("Demo-200"))
                .andExpect(jsonPath("$.startDate").value("2026-02-01T12:30:45"));
        api.perform(post(LOANS).contentType(APPLICATION_JSON).content(LOAN.formatted("Bad", "2026-02-30")))
                .andExpect(status().isBadRequest());
        api.perform(post(LOANS).contentType(APPLICATION_JSON).content(LOAN.formatted("Demo-100", "2026-03-01")))
                .andExpect(status().isConflict());
    }

    @Test
    void checksExistenceAndCountsByStatus() throws Exception {
        api.perform(get(LOANS + "/exists/1")).andExpect(content().string("true"));
        api.perform(get(LOANS + "/exists/99999")).andExpect(content().string("false"));
        api.perform(get(LOANS + "/user/2/has-loans")).andExpect(jsonPath("$.activeLoans").value(1))
                .andExpect(jsonPath("$.pendingLoans").value(1));
    }

    @Test
    void validatesEveryLoanBeforeChangingOwnership() throws Exception {
        String request = """
                {"fromUsername":"ALEX","toUsername":"LINDA","loanIds":%s}
                """;
        api.perform(post(LOANS + "/transfer").contentType(APPLICATION_JSON).content(request.formatted("[1,99999]")))
                .andExpect(status().isNotFound());
        api.perform(post(LOANS + "/transfer").contentType(APPLICATION_JSON).content(request.formatted("[1,3]")))
                .andExpect(status().isConflict());
        api.perform(get(LOANS + "/1")).andExpect(jsonPath("$.username").value("ALEX"));
        api.perform(post(LOANS + "/transfer").contentType(APPLICATION_JSON).content(request.formatted("[1]")))
                .andExpect(status().isOk());
        api.perform(get(LOANS + "/1")).andExpect(jsonPath("$.username").value("LINDA"));
    }

    @Test
    void rechecksChatbotSourceStatusAtTransferTime() throws Exception {
        api.perform(post(LOANS + "/transfer").contentType(APPLICATION_JSON).content("""
                {"fromUsername":"LINDA","toUsername":"BRIAN","requireSourceOoo":true}
                """)).andExpect(status().isConflict());
        api.perform(get(LOANS + "/3")).andExpect(jsonPath("$.username").value("LINDA"));
    }

    private static final String KEY = "Idempotency-Key";
    private static final String STATUS = "/api/users/username/linda/ooo";
    private static final String TRANSFER = LOANS + "/transfer";

    @Test
    void statusReplayReturnsOriginalResponseWithoutUndoingALaterChange() throws Exception {
        String key = UUID.randomUUID().toString();
        var first = api.perform(put(STATUS).header(KEY, key).contentType(APPLICATION_JSON)
                        .content("{\"oooStatus\":true}"))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        api.perform(put(STATUS).header(KEY, UUID.randomUUID()).contentType(APPLICATION_JSON)
                        .content("{\"oooStatus\":false}")).andExpect(status().isOk());
        api.perform(put(STATUS).header(KEY, key).contentType(APPLICATION_JSON)
                        .content("{\"oooStatus\":true}"))
                .andExpect(status().isOk()).andExpect(content().string(first));
        api.perform(get(STATUS)).andExpect(content().string("false"));
        api.perform(put(STATUS).header(KEY, key).contentType(APPLICATION_JSON)
                        .content("{\"oooStatus\":false}")).andExpect(status().isConflict());
    }

    @Test
    void selectedLoanKeyIgnoresOrderAndCaseButRejectsScopeChanges() throws Exception {
        String key = UUID.randomUUID().toString();
        String payload = """
                {"fromUsername":"alex","toUsername":"linda","loanIds":%s}
                """;
        api.perform(post(TRANSFER).header(KEY, key).contentType(APPLICATION_JSON)
                .content(payload.formatted("[1,2]"))).andExpect(status().isOk());
        api.perform(post(TRANSFER).header(KEY, key).contentType(APPLICATION_JSON)
                .content(payload.formatted("[2,1,1]").replace("alex", "ALEX"))).andExpect(status().isOk());
        api.perform(post(TRANSFER).header(KEY, key).contentType(APPLICATION_JSON)
                .content(payload.formatted("[]"))).andExpect(status().isConflict());
    }

    @Test
    @Transactional(propagation = Propagation.NOT_SUPPORTED)
    void concurrentTransferCommitsOnceAndReplayLeavesNewAssignmentsAlone(
            @Autowired WriteReceiptRepository receipts) throws Exception {
        String key = UUID.randomUUID().toString();
        String payload = """
                {"fromUsername":"alex","toUsername":"linda","requireSourceOoo":true}
                """;
        long before = receipts.count();
        var start = new CyclicBarrier(2);
        Callable<Integer> submit = () -> {
            start.await(10, TimeUnit.SECONDS);
            return api.perform(post(TRANSFER).header(KEY, key).contentType(APPLICATION_JSON)
                    .content(payload)).andReturn().getResponse().getStatus();
        };
        try (var pool = Executors.newFixedThreadPool(2)) {
            var first = pool.submit(submit);
            var second = pool.submit(submit);
            assertEquals(200, first.get(20, TimeUnit.SECONDS));
            assertEquals(200, second.get(20, TimeUnit.SECONDS));
            assertEquals(before + 1, receipts.count());
            api.perform(get(LOANS + "/1")).andExpect(jsonPath("$.username").value("LINDA"));
        } finally {
            api.perform(post(TRANSFER).contentType(APPLICATION_JSON).content("""
                    {"fromUsername":"linda","toUsername":"alex","loanIds":[1,2]}
                    """)).andExpect(status().isOk());
        }
        api.perform(post(TRANSFER).header(KEY, key).contentType(APPLICATION_JSON)
                .content(payload)).andExpect(status().isOk());
        api.perform(get(LOANS + "/1")).andExpect(jsonPath("$.username").value("ALEX"));
    }

    @Test
    @Transactional(propagation = Propagation.NOT_SUPPORTED)
    void failedWriteDoesNotReserveKey(@Autowired WriteReceiptRepository receipts) throws Exception {
        String key = UUID.randomUUID().toString();
        long before = receipts.count();
        api.perform(post(TRANSFER).header(KEY, key).contentType(APPLICATION_JSON).content("""
                {"fromUsername":"alex","toUsername":"linda","loanIds":[1,99999]}
                """)).andExpect(status().isNotFound());
        assertEquals(before, receipts.count());
        api.perform(get(LOANS + "/1")).andExpect(jsonPath("$.username").value("ALEX"));
        api.perform(put(STATUS).header(KEY, key).contentType(APPLICATION_JSON)
                .content("{\"oooStatus\":false}")).andExpect(status().isOk());
    }

    @Test
    void expiredReceiptIsRemovedOnNextKeyedWrite(@Autowired WriteReceiptRepository receipts,
                                                  @Autowired EntityManager entityManager) throws Exception {
        receipts.saveAndFlush(new WriteReceipt("expired", "test", null, Instant.EPOCH));
        entityManager.clear();
        api.perform(put(STATUS).header(KEY, UUID.randomUUID()).contentType(APPLICATION_JSON)
                .content("{\"oooStatus\":true}")).andExpect(status().isOk());
        assertFalse(receipts.existsById("expired"));
    }
}
