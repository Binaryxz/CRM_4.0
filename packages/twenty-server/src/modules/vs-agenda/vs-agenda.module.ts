import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';

import { ConnectedAccountEntity } from 'src/engine/metadata-modules/connected-account/entities/connected-account.entity';
import { OAuth2ClientManagerModule } from 'src/modules/connected-account/oauth2-client-manager/oauth2-client-manager.module';
import { VsAgendaController } from 'src/modules/vs-agenda/vs-agenda.controller';

@Module({
  imports: [
    OAuth2ClientManagerModule,
    TypeOrmModule.forFeature([ConnectedAccountEntity]),
  ],
  controllers: [VsAgendaController],
})
export class VsAgendaModule {}
