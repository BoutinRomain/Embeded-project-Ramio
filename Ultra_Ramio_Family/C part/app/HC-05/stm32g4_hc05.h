/*
 * stm32g4_hc05.h
 *
 *  Created on: Oct 1, 2024
 *      Author: Nirgal
 */

#ifndef BSP_HC_05_STM32G4_HC05_H_
#define BSP_HC_05_STM32G4_HC05_H_

#include <stdint.h>
#include "stm32g4_uart.h"

#define HC05_UART_ID		UART1_ID	//UART du HC-05 (PA9 / PA10)
#define HC05_BAUDRATE		115200
#define HC05_MAX_PAYLOAD	200			//taille max d'un message


typedef void (*hc05_rx_callback_t)(uint8_t type, const uint8_t* payload, uint8_t len);

void HC05_set_echo_for_AT_mode(void);
void HC05_init(hc05_rx_callback_t callback);
void HC05_send(uint8_t type, const uint8_t* payload, uint8_t len);

void HC05_process_rx(void);

#endif
